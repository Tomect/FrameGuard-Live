"""Native NDI subprocess interface. No Python packages or bundled SDK needed."""
import sys
import ipaddress
import math
import os
from pathlib import Path
import selectors
import subprocess
import time
import struct
import zlib
import uuid

HELPER=(Path(sys.executable).resolve().parent.parent/'Helpers'/'ndi_probe' if getattr(sys,'frozen',False) else Path(__file__).resolve().parent.parent/'ndi_probe'/'ndi_probe')


def helper_environment():
    # Do not allow inherited loader overrides to redirect native dependencies.
    return {key:value for key,value in os.environ.items() if not key.startswith('DYLD_') and key not in ('LD_LIBRARY_PATH','LD_PRELOAD','LD_AUDIT')}


def available():
    return HELPER.is_file() and os.access(HELPER,os.X_OK)


def source_ip(address):
    try: return str(ipaddress.IPv4Address(address.split(':',1)[0]))
    except ValueError: return ''


def scan():
    if not available(): raise ValueError('NDI helper not built. Run ndi_probe/build.sh and restart or rescan.')
    try:
        p=subprocess.run([str(HELPER),'scan'],capture_output=True,text=True,timeout=12,check=True,env=helper_environment())
    except subprocess.CalledProcessError as e: raise ValueError('NDI scan failed: '+e.stderr.strip()[:300]) from e
    except (OSError,subprocess.TimeoutExpired) as e: raise ValueError('NDI scan could not complete: '+str(e)) from e
    sources=[]
    for line in p.stdout.splitlines():
        name,sep,address=line.partition('\t')
        if sep and name:
            source={'name':name,'address':address,'ip':source_ip(address)}
            if source not in sources: sources.append(source)
    return sources


def parse_report(line):
    tag,elapsed,frames,age,w,h,ever=line.split(',')
    if tag!='W': raise ValueError('Unknown helper report')
    elapsed,age=float(elapsed),float(age); frames,w,h,ever=map(int,(frames,w,h,ever))
    if not all(math.isfinite(v) and v>=0 for v in (elapsed,age)) or min(frames,w,h)<0 or ever not in (0,1): raise ValueError('Invalid helper report')
    return elapsed,frames,age,w,h,bool(ever)


def parse_integrity(fields):
    if len(fields)!=4: raise ValueError('Invalid integrity report')
    brightness,black_age,frozen_age,change=map(float,fields)
    if not all(math.isfinite(x) and x>=-1 for x in (brightness,black_age,frozen_age,change)) or brightness>100 or change>100:
        raise ValueError('Invalid integrity metrics')
    return {'brightness':brightness,'black_age':black_age,'frozen_age':frozen_age,'change':change}


def integrity_status(c,metrics):
    """Native durations already include the independently configured timeout."""
    if not (c['black_enabled'] or c['freeze_enabled']): return ''
    if not metrics or metrics['brightness']<0: return None
    reasons=[]
    if c['black_enabled'] and metrics['black_age']>=c['black_timeout']: reasons.append('Black video')
    if c['freeze_enabled'] and metrics['frozen_age']>=c['freeze_timeout']: reasons.append('Frozen video')
    return ' + '.join(reasons)


def parse_thumbnail(line):
    tag,w,h,hexrgb=line.split(',',3); w,h=int(w),int(h)
    if tag!='T' or not 1<=w<=160 or not 1<=h<=160 or len(hexrgb)!=w*h*6: raise ValueError('Invalid thumbnail dimensions')
    rgb=bytes.fromhex(hexrgb)
    if len(rgb)!=w*h*3: raise ValueError('Invalid thumbnail data')
    def chunk(kind,data):
        return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
    raw=b''.join(b'\0'+rgb[y*w*3:(y+1)*w*3] for y in range(h))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,1))+chunk(b'IEND',b'')
    return {'png':png,'token':uuid.uuid4().hex,'stamp':time.monotonic(),'width':w,'height':h}


def observations(c,stop):
    """Yield (healthy, bad onset, diagnostics, infrastructure error).
    A helper crash after launch is signal loss, never silently substituted with ping.
    """
    started=time.monotonic(); last_frame=None; missing_since=started
    # Distinguish intermittent reception from the configured failure deadline.
    gap=min(.35,c['timeout']/2)
    analyse=c['black_enabled'] or c['freeze_enabled']
    unknown_since=None
    while not stop.is_set():
        if not available():
            yield None,None,{},'NDI helper unavailable — build it with ndi_probe/build.sh'
            stop.wait(.5); continue
        proc=None; selector=None; note='Starting NDI receiver'; last_report=time.monotonic(); buf=b''; recent=[]; diag={}; thumb=None; metrics=None
        try:
            args=[str(HELPER),'watch',c['ndi_name'],c['ndi_address'],str(c.get('thumbnail_interval',5) if c.get('thumbnail_enabled') else 0)]
            if analyse: args += [str(c['black_limit'] if c['black_enabled'] else -1),str(c['freeze_limit'] if c['freeze_enabled'] else -1),str(gap)]
            proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0,env=helper_environment())
            selector=selectors.DefaultSelector(); selector.register(proc.stdout,selectors.EVENT_READ)
            while not stop.is_set():
                ready=selector.select(.1); now=time.monotonic()
                if ready:
                    data=os.read(proc.stdout.fileno(),65536)
                    if not data: break
                    buf+=data
                    if len(buf)>262144: raise RuntimeError('Invalid NDI helper output')
                    while b'\n' in buf:
                        raw,buf=buf.split(b'\n',1)
                        try:
                            line=raw.decode().strip()
                            if line.startswith('T,'):
                                if c.get('thumbnail_enabled'): thumb=parse_thumbnail(line)
                                continue
                            fields=line.split(',')
                            elapsed,frames,age,w,h,ever=parse_report(','.join(fields[:7]))
                            metrics=parse_integrity(fields[7:]) if len(fields)>7 else None
                        except (ValueError,UnicodeError): continue
                        last_report=now; note=''; recent.append((elapsed,frames)); recent=[x for x in recent if elapsed-x[0]<=1]
                        if ever: last_frame=now-age
                        diag={'fps':round(sum(x[1] for x in recent)/max(.1,min(1,elapsed)),1),'width':w,'height':h,'frame_age':round(age,2) if ever else None,'note':''}
                if now-last_report>3: note='NDI helper stopped reporting; restarting'; break
                if proc.poll() is not None: break
                frame_present=last_frame is not None and now-last_frame<=gap
                age=now-last_frame if last_frame is not None else None
                fault=integrity_status(c,metrics) if frame_present else ''
                good=frame_present and fault==''
                if frame_present and fault is None:
                    if unknown_since is None: unknown_since=now
                    onset=unknown_since; reason='Video integrity data unavailable'
                else:
                    unknown_since=None
                    onset=last_frame if last_frame is not None else missing_since
                    reason=fault or 'Missing NDI frames'
                yield good,onset,{**diag,'_thumbnail':thumb,'frame_age':round(age,2) if age is not None else None,'note':note,'frame_present':frame_present,'integrity':metrics if frame_present else None,'integrity_confirmed':bool(frame_present and fault),'failure_reason':reason if not good else ''},''
                if frame_present: thumb=None
            note=note or 'NDI receiver exited; reconnecting'
        except (OSError,RuntimeError) as e: note='NDI receiver error: '+str(e)
        finally:
            if selector: selector.close()
            if proc:
                if proc.poll() is None:
                    proc.terminate()
                    try: proc.wait(timeout=1)
                    except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                proc.stdout.close()
        if stop.is_set(): break
        until=time.monotonic()+1
        while not stop.is_set() and time.monotonic()<until:
            now=time.monotonic()
            yield False,last_frame if last_frame is not None else missing_since,{'note':note,'frame_present':False,'failure_reason':'Missing NDI frames','frame_age':round(now-last_frame,2) if last_frame is not None else None},''
            stop.wait(.1)

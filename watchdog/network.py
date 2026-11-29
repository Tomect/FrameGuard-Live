"""Independent, bounded network diagnostics. Never determines camera health."""
import collections, datetime, ipaddress, math, platform, re, socket, statistics, subprocess, threading, time
from . import ndi


def ping_sample(ip):
    ip=str(ipaddress.IPv4Address(ip))
    cmd=['ping','-n','-c','1','-W','800' if platform.system()=='Darwin' else '1',ip]
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=1.5)
    except subprocess.TimeoutExpired: return None
    if p.returncode==0:
        m=re.search(r'time[=<]\s*([\d.]+)\s*ms',p.stdout)
        if not m: raise RuntimeError('Ping reply without measurable RTT')
        return float(m.group(1))
    if p.stderr.strip() or p.returncode not in (1,2): raise RuntimeError('Ping command failed')
    return None


class Samples:
    def __init__(self): self.values=collections.deque(maxlen=120); self.latest=None
    def add(self,rtt,now):
        if rtt is not None and (not math.isfinite(rtt) or rtt<0): raise ValueError('Invalid RTT')
        self.values.append((now,rtt)); self.latest=rtt
    def snapshot(self,now,c):
        vals=[v for t,v in self.values if now-t<=300]
        good=[v for v in vals if v is not None]; n=len(vals)
        diffs=[abs(a-b) for a,b in zip(vals,vals[1:]) if a is not None and b is not None]
        loss=100*(n-len(good))/n if n else None
        avg=statistics.mean(good) if good else None
        jitter=statistics.mean(diffs) if diffs else None
        latest=vals[-1] if vals else None
        reasons=[]
        if len(vals)>=5 and loss>=c['net_loss']: reasons.append('ICMP loss')
        if len(good)>=3 and avg>=c['net_latency']: reasons.append('High mean RTT')
        if len(diffs)>=3 and jitter>=c['net_jitter']: reasons.append('High RTT variation')
        if len(vals)>=2 and vals[-2:]==[None,None]: reasons.append('Consecutive ICMP timeouts')
        return dict(samples=n,latest_ms=latest,mean_ms=avg,min_ms=min(good) if good else None,max_ms=max(good) if good else None,jitter_ms=jitter,loss_pct=loss,degraded=bool(reasons),reasons=reasons,window_seconds=300,history=[{'age':round(now-t,2),'rtt':v} for t,v in self.values if now-t<=300])


def port_status(ip,address):
    # Only the exact advertised endpoint, never a port scan.
    try: host,port=address.rsplit(':',1); port=int(port)
    except (ValueError,AttributeError): return 'Not advertised'
    if ndi.source_ip(address)!=ip or not 1<=port<=65535: return 'Not advertised'
    try:
        with socket.create_connection((ip,port),timeout=.6): return 'TCP connection accepted'
    except OSError: return 'TCP connection not established'


def route_status(ip):
    if platform.system()!='Darwin': return {'route':'Unavailable on this platform'}
    try:
        p=subprocess.run(['/sbin/route','-n','get',ip],capture_output=True,text=True,timeout=1)
        if p.returncode: return {'route':'No route reported'}
        fields=dict((k.strip(),v.strip()) for line in p.stdout.splitlines() if ':' in line for k,v in [line.split(':',1)])
        result={'route':'Route present','interface':fields.get('interface','Unknown')}
        gateway=fields.get('gateway','')
        # Only a routed next hop; directly connected hosts have no separate gateway.
        if 'GATEWAY' in fields.get('flags',''):
            try:
                gateway=str(ipaddress.IPv4Address(gateway))
                if gateway!=ip:
                    rtt=ping_sample(gateway); result['gateway']='Responds' if rtt is not None else 'No ICMP reply'
            except (ValueError,RuntimeError,OSError): result['gateway']='Unavailable'
        return result
    except (OSError,subprocess.TimeoutExpired): return {'route':'Route check unavailable'}


class LossChecks:
    """A shared discovery cache prevents a scan storm if all cameras fail."""
    def __init__(self): self.lock=threading.Lock(); self.scanned=-math.inf; self.sources=None
    def __call__(self,c,ip):
        with self.lock:
            if time.monotonic()-self.scanned>=15:
                try: self.sources=ndi.scan()
                except (ValueError,OSError): self.sources=None
                self.scanned=time.monotonic()
            sources=self.sources
        if sources is None: discovery='Discovery unavailable'
        else:
            matches=[s for s in sources if s['name']==c['ndi_name']]
            discovery='Not discovered' if not matches else 'Ambiguous source name' if len(matches)>1 else 'Advertised at configured address' if matches[0]['address']==c['ndi_address'] else 'Advertised at different address'
        return {'discovery':discovery,'tcp':port_status(ip,c['ndi_address']),**route_status(ip)}

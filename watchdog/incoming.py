"""Opt-in strict UDP OSC control and bounded local diagnostics."""
import datetime, ipaddress, json, re, socket, threading
from collections import deque
from .osc import packet
from .config import save

ACTIONS={'/frameguard/arm':'arm_all','/frameguard/disarm':'disarm_all','/frameguard/monitor/start':'start_all','/frameguard/monitor/stop':'stop_all','/frameguard/global/restore':'global_restore','/frameguard/global/reset':'global_reset'}
AUDIO=('/frameguard/audio/mute','/frameguard/audio/unmute','/frameguard/audio/ack')
CAMERA=re.compile(r'/frameguard/camera/([a-z0-9_-]{1,36})/(arm|disarm|fail|restore|reset)')

def validate_settings(raw):
    if not isinstance(raw,dict): raise ValueError('OSC settings must be an object')
    enabled=raw.get('enabled',False)
    if not isinstance(enabled,bool): raise ValueError('Invalid enabled setting')
    bind=str(ipaddress.IPv4Address(raw.get('bind','127.0.0.1')))
    allow=raw.get('allow',[])
    if not isinstance(allow,list) or len(allow)>32: raise ValueError('Use up to 32 source IPv4 addresses')
    allow=list(dict.fromkeys(str(ipaddress.IPv4Address(x)) for x in allow))
    address=ipaddress.IPv4Address(bind)
    private=any(address in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
    if not address.is_loopback and (not private or not allow): raise ValueError('LAN OSC requires a specific private IPv4 and explicit source allowlist')
    for peer in allow:
        a=ipaddress.IPv4Address(peer)
        if not a.is_loopback and not any(a in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')): raise ValueError('Only loopback or private source IPv4 addresses are supported')
    port=raw.get('port',53010); reply=raw.get('reply_port',0)
    if type(port) is not int or not 1<=port<=65535 or type(reply) is not int or not 0<=reply<=65535 or reply==port: raise ValueError('Invalid OSC listen or reply port')
    return {'enabled':enabled,'bind':bind,'port':port,'allow':allow,'reply_port':reply}

def decode(data):
    if not 8<=len(data)<=512 or len(data)%4: raise ValueError('Invalid OSC size')
    end=data.find(b'\0')
    if end<1: raise ValueError('Invalid OSC address')
    address=data[:end].decode('ascii')
    if packet(address)!=data: raise ValueError('Only argument-free OSC commands are supported')
    return address

def dispatch(controller,address):
    if address in ACTIONS: return controller.command(ACTIONS[address],confirmed=False)
    if address in AUDIO: return controller.alert_command(address.rsplit('/',1)[1])
    m=CAMERA.fullmatch(address)
    if m:
        key,action=m.groups()
        # Keep existing UUID path and resolve explicit unique aliases only.
        cid=next((c['id'] for c in controller.show['cameras'] if c['id']==key or c.get('osc_alias')==key),None)
        if cid is None: raise ValueError('Unknown camera')
        return controller.command('failure' if action=='fail' else action,cid,confirmed=False)
    raise ValueError('Unknown OSC command')

class IncomingOSC:
    def __init__(self,controller,bind,port,allow=(),reply_port=0):
        self.controller=controller
        # Port zero is allowed only for direct ephemeral socket tests.
        settings=validate_settings({'enabled':True,'bind':bind,'port':port or 53010,'allow':list(allow),'reply_port':reply_port})
        self.bind=settings['bind']; self.allowed=set(settings['allow']) or {'127.0.0.1'}
        self.reply_port=reply_port; self.lock=threading.Lock()
        self.counts={'received':0,'accepted':0,'rejected':0,'reply_errors':0}
        self.history=deque(maxlen=50); self.error=''
        self.socket=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try: self.socket.bind((self.bind,port)); self.socket.settimeout(.2)
        except Exception: self.socket.close(); raise
        self.port=self.socket.getsockname()[1]; self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True,name='incoming-osc'); self.thread.start()
    def record(self,peer,address,status,reason):
        with self.lock:
            self.counts[status]+=1
            self.history.appendleft({'stamp':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'source':peer[0],'address':address[:160],'status':status,'reason':reason[:200]})
    def snapshot(self):
        with self.lock:
            return {'listening':self.thread.is_alive() and not self.stop.is_set(),'bind':self.bind,'port':self.port,'reply_port':self.reply_port,'allow':sorted(self.allowed),'error':self.error,**self.counts,'history':list(self.history)}
    def run(self):
        while not self.stop.is_set():
            try: data,peer=self.socket.recvfrom(513)
            except socket.timeout: continue
            except OSError as e:
                if not self.stop.is_set():
                    with self.lock: self.error=str(e)[:200]
                break
            with self.lock: self.counts['received']+=1
            address=''; status='rejected'; reason=''
            if peer[0] not in self.allowed:
                self.record(peer,'',status,'Source not authorised'); continue
            try: address=decode(data)
            except (ValueError,UnicodeError) as e:
                self.record(peer,'',status,str(e)); continue
            try:
                with self.controller.lock:
                    if self.controller.closed or self.stop.is_set(): return
                    dispatch(self.controller,address)
                    status='accepted'
                    try: self.controller.log('','Incoming OSC accepted from '+peer[0]+': '+address)
                    except Exception: reason='Command handled; event log write failed'
            except (ValueError,PermissionError,KeyError) as e: reason=str(e)
            except Exception:
                reason='Internal command error'; status='rejected'
            self.record(peer,address,status,reason)
            # Explicit opt-in reply port on the authorised source host, no reply
            # to malformed/unknown commands or reply messages. Not delivery proof.
            if self.reply_port and (address in ACTIONS or address in AUDIO or CAMERA.fullmatch(address)):
                try: self.socket.sendto(packet('/frameguard/reply',[status,address,reason[:200]]),(peer[0],self.reply_port))
                except OSError:
                    with self.lock: self.counts['reply_errors']+=1
    def request_stop(self):
        self.stop.set(); self.socket.close()
    def close(self):
        self.request_stop(); self.thread.join(2)

class OSCService:
    """App-level persisted settings; changes apply on next launch, not mid-show."""
    def __init__(self,controller,override=None):
        self.controller=controller; self.path=controller.dir/'incoming-osc.json'
        self.error=''; self.listener=None; self.config_error=''; self.paused=False; self.lifecycle=threading.Lock()
        try: self.saved=validate_settings(json.loads(self.path.read_text()) if self.path.exists() else {})
        except (ValueError,OSError,TypeError) as e:
            self.saved=validate_settings({}); self.config_error='Saved OSC settings invalid: '+str(e)
        self.active=validate_settings(override) if override is not None else dict(self.saved)
        self.override=override is not None
        if self.active['enabled']:
            try:
                self.listener=IncomingOSC(controller,self.active['bind'],self.active['port'],self.active['allow'],self.active['reply_port'])
            except (OSError,ValueError) as e: self.error=str(e)[:200]
    def configure(self,raw):
        new=validate_settings(raw)
        with self.controller.lock:
            if any(s.armed for s in self.controller.states.values()) or self.controller.global_latched: raise PermissionError('Disarm and reset global fallback before saving OSC settings')
            save(self.path,new); self.saved=new; self.config_error=''
            self.controller.log('','Incoming OSC settings saved; restart required')
    def control(self,action,confirmed=False):
        if action not in ('stop','resume'): raise ValueError('Unknown OSC listener action')
        # Serialise lifecycle changes, but never join the receiver while holding
        # the controller lock: the receiver may be waiting for that lock.
        with self.lifecycle:
            with self.controller.lock:
                if self.controller.closed: raise ValueError('Application closing')
                if not self.active['enabled']: raise ValueError('Enable incoming OSC in settings and restart first')
                old=self.listener
                if action=='stop':
                    if self.paused: return
                    if (any(s.armed for s in self.controller.states.values()) or self.controller.global_latched) and not confirmed:
                        raise PermissionError('Confirm stopping incoming OSC while armed or global fallback latched')
                    self.paused=True
                    if old: old.request_stop()
                    self.controller.log('','Incoming OSC stopped by operator for this session')
                elif old and old.snapshot()['listening']: return
                elif (any(s.armed for s in self.controller.states.values()) or self.controller.global_latched) and not confirmed:
                    raise PermissionError('Confirm resuming incoming OSC while armed or global fallback latched')
            if old: old.close()
            if action=='stop': return
            if old and old.thread.is_alive(): raise ValueError('Previous OSC receiver has not stopped; retry')
            with self.controller.lock:
                # Recheck armed state after releasing the lock to join the receiver.
                if (any(s.armed for s in self.controller.states.values()) or self.controller.global_latched) and not confirmed:
                    raise PermissionError('Confirm resuming incoming OSC while armed or global fallback latched')
                try:
                    new=IncomingOSC(self.controller,self.active['bind'],self.active['port'],self.active['allow'],self.active['reply_port'])
                except (OSError,ValueError) as exc:
                    self.error=str(exc)[:200]
                    raise ValueError('Unable to resume OSC: '+self.error) from exc
                if old:
                    with old.lock, new.lock:
                        for key,value in old.counts.items(): new.counts[key]+=value
                        new.history.extend(old.history)
                self.listener=new; self.paused=False; self.error=''
                self.controller.log('','Incoming OSC resumed by operator')
    def snapshot(self):
        result=self.listener.snapshot() if self.listener else {'listening':False,'received':0,'accepted':0,'rejected':0,'reply_errors':0,'history':[],'error':self.error}
        return {**result,'error':self.error or result['error'],'paused':self.paused,'saved':dict(self.saved),'active':dict(self.active),'override':self.override,'restart_required':self.saved!=self.active,'config_error':self.config_error}
    def close(self):
        with self.lifecycle:
            if self.listener: self.listener.close()

"""Opt-in UDP OSC control; strict address-only messages and exact source allowlist."""
import ipaddress, re, socket, threading
from .osc import packet

def decode(data):
    if not 8<=len(data)<=512 or len(data)%4: raise ValueError('Invalid OSC size')
    end=data.find(b'\0')
    if end<1: raise ValueError('Invalid OSC address')
    address=data[:end].decode('ascii')
    if packet(address)!=data: raise ValueError('Only argument-free OSC commands are supported')
    return address

def dispatch(controller,address):
    actions={'/frameguard/arm':'arm_all','/frameguard/disarm':'disarm_all','/frameguard/monitor/start':'start_all','/frameguard/monitor/stop':'stop_all','/frameguard/global/restore':'global_restore','/frameguard/global/reset':'global_reset'}
    if address in actions: return controller.command(actions[address],confirmed=False)
    if address in ('/frameguard/audio/mute','/frameguard/audio/unmute','/frameguard/audio/ack'):
        return controller.alert_command(address.rsplit('/',1)[1])
    m=re.fullmatch(r'/frameguard/camera/([a-f0-9-]{36})/(arm|disarm|fail|restore|reset)',address)
    if m:
        cid,action=m.groups()
        return controller.command('failure' if action=='fail' else action,cid,confirmed=False)
    raise ValueError('Unknown OSC command')

class IncomingOSC:
    def __init__(self,controller,bind,port,allow=()):
        self.controller=controller
        address=ipaddress.IPv4Address(bind)
        private=any(address in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
        if not address.is_loopback and (not private or not allow): raise ValueError('LAN OSC requires a specific private IPv4 and explicit source allowlist')
        self.allowed={str(ipaddress.IPv4Address(x)) for x in allow} or {'127.0.0.1'}
        self.socket=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        try: self.socket.bind((str(address),port)); self.socket.settimeout(.2)
        except Exception: self.socket.close(); raise
        self.port=self.socket.getsockname()[1]; self.stop=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True); self.thread.start()
    def run(self):
        while not self.stop.is_set():
            try: data,peer=self.socket.recvfrom(513)
            except socket.timeout: continue
            except OSError: break
            if peer[0] not in self.allowed: continue
            try:
                address=decode(data)
                with self.controller.lock:
                    if self.controller.closed: return
                    dispatch(self.controller,address)
                    self.controller.log('','Incoming OSC accepted from '+peer[0]+': '+address)
            except (ValueError,PermissionError,KeyError,UnicodeError):
                # Invalid or confirmation-required commands never bypass GUI confirmation.
                continue
    def close(self):
        self.stop.set(); self.socket.close(); self.thread.join(2)

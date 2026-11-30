import ipaddress, json, math, os, tempfile, uuid, re
from pathlib import Path
from .osc import packet

DEFAULTS={'timeout':2.0,'recovery':5.0,'amber':120.0,'window':120.0,'threshold':3,'auto_restore':True,'osc_host':'127.0.0.1','osc_port':53000,'mode':'continuous','method':'ip','thumbnail_enabled':False,'thumbnail_interval':5.0,'audible':True,'black_enabled':False,'black_timeout':3.0,'black_limit':5.0,'freeze_enabled':False,'freeze_timeout':5.0,'freeze_limit':1.0,'net_enabled':True,'net_interval':5.0,'net_latency':80.0,'net_jitter':30.0,'net_loss':20.0}

def ipv4(s): return str(ipaddress.IPv4Address(s))

def validate_camera(raw):
    c={**DEFAULTS,**raw}
    c['id']=str(uuid.UUID(c['id'])) if c.get('id') else str(uuid.uuid4())
    c['name']=str(c.get('name','')).strip()
    c['osc_alias']=str(c.get('osc_alias','')).strip().lower()
    if c['osc_alias'] and not re.fullmatch(r'[a-z0-9_-]{1,32}',c['osc_alias']): raise ValueError('OSC alias must be 1–32 letters, digits, hyphens or underscores')
    if not c['name'] or len(c['name'])>100: raise ValueError('Camera name must contain 1–100 characters')
    if c['method'] not in ('ip','ndi'): raise ValueError('Invalid monitoring method')
    c['ip']=ipv4(c['ip']) if c.get('ip') else ''
    if c['method']=='ip' and not c['ip']: raise ValueError('IP monitoring requires an IPv4 address')
    c['osc_host']=ipv4(c['osc_host'])
    for key,lo,hi in [('timeout',0.5,3600),('recovery',0,3600),('amber',0,86400),('window',1,86400),('thumbnail_interval',1,60),('black_timeout',0.5,3600),('freeze_timeout',0.5,3600),('black_limit',0,100),('freeze_limit',0,100),('net_interval',2,60),('net_latency',1,2000),('net_jitter',1,2000),('net_loss',1,100)]:
        c[key]=float(c[key])
        if not math.isfinite(c[key]) or not lo<=c[key]<=hi: raise ValueError(f'{key} must be {lo}–{hi} seconds')
    for key,lo,hi in [('threshold',1,1000),('osc_port',1,65535)]:
        v=float(c[key]); c[key]=int(v)
        if v!=c[key] or not lo<=v<=hi: raise ValueError(f'Invalid {key}')
    for key in ['auto_restore','enabled','thumbnail_enabled','audible','black_enabled','freeze_enabled','net_enabled']:
        c[key]=c.get(key,True)
        if not isinstance(c[key],bool): raise ValueError(f'{key} must be boolean')
    if c['method']=='ip' and (c['black_enabled'] or c['freeze_enabled']): raise ValueError('Video integrity checks require NDI monitoring')
    if c['mode'] not in ('continuous','external'): raise ValueError('Invalid arming mode')
    for kind in ['failure','restore']:
        c[kind]=str(c.get(kind,'')).strip(); c[kind+'_args']=c.get(kind+'_args',[])
        if not isinstance(c[kind+'_args'],list): raise ValueError('OSC arguments must be a JSON array')
        if c[kind]: packet(c[kind],c[kind+'_args'])
        elif c[kind+'_args']: raise ValueError('OSC address required when arguments are supplied')
    c['ndi_name']=str(c.get('ndi_name','')).strip()
    c['ndi_address']=str(c.get('ndi_address','')).strip()
    for k in ('ndi_name','ndi_address'):
        if len(c[k])>500 or any(ord(ch)<32 for ch in c[k]): raise ValueError('Invalid NDI source identity')
    if c['method']=='ndi' and not c['ndi_name']: raise ValueError('NDI monitoring requires a source name')
    keys=['id','name','osc_alias','ip','enabled','ndi_name','ndi_address','failure','restore','failure_args','restore_args',*DEFAULTS]
    return {k:c[k] for k in keys}

def validate_global(raw):
    g={'enabled':False,'mode':'count','count':2,'percentage':50,'osc_host':'127.0.0.1','osc_port':53000,'failure':'','restore':'','failure_args':[],'restore_args':[],**raw}
    if not isinstance(g['enabled'],bool) or g['mode'] not in ('count','percentage'): raise ValueError('Invalid global fallback settings')
    for k,lo,hi in [('count',1,100000),('percentage',1,100),('osc_port',1,65535)]:
        v=float(g[k]); g[k]=int(v)
        if v!=g[k] or not lo<=v<=hi: raise ValueError('Invalid global '+k)
    g['osc_host']=ipv4(g['osc_host'])
    for k in ('failure','restore'):
        g[k]=str(g[k]).strip()
        if not isinstance(g[k+'_args'],list): raise ValueError('Global OSC arguments must be a JSON array')
        if g[k]: packet(g[k],g[k+'_args'])
        elif g[k+'_args']: raise ValueError('Global OSC address required')
    if g['enabled'] and not g['failure']: raise ValueError('Global fallback requires a failure OSC command')
    return {k:g[k] for k in ('enabled','mode','count','percentage','osc_host','osc_port','failure','restore','failure_args','restore_args')}

def validate_show(raw):
    if raw.get('schema_version',1)!=1: raise ValueError('Unsupported configuration version')
    name=str(raw.get('name','Untitled show')).strip()
    if not name or len(name)>100: raise ValueError('Invalid show name')
    cams=[validate_camera(c) for c in raw.get('cameras',[])]
    if len({c['id'] for c in cams})!=len(cams): raise ValueError('Duplicate camera IDs')
    aliases=[c['osc_alias'] for c in cams if c['osc_alias']]
    if len(set(aliases))!=len(aliases): raise ValueError('Camera OSC aliases must be unique')
    audio=raw.get('audio',{})
    mode=audio.get('mode','off')
    if mode not in ('off','once','repeat'): raise ValueError('Invalid alert mode')
    interval=float(audio.get('interval',10))
    if not math.isfinite(interval) or not 2<=interval<=120: raise ValueError('Alert repeat interval must be 2–120 seconds')
    sound=audio.get('sound','default')
    if not isinstance(sound,str) or not (sound in ('default','Glass','Ping','Basso','Sosumi','spoken') or re.fullmatch(r'custom:[a-f0-9]{64}',sound)): raise ValueError('Invalid alert sound')
    volume=float(audio.get('volume',100))
    if not math.isfinite(volume) or not 0<=volume<=100: raise ValueError('Volume must be 0–100')
    return {'schema_version':1,'name':name,'cameras':cams,'audio':{'mode':mode,'interval':interval,'sound':sound,'volume':volume},'global_fallback':validate_global(raw.get('global_fallback',{}))}

def save(path, data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.config-')
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(data,f,indent=2,allow_nan=False); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

import argparse, json, threading, webbrowser, getpass, ipaddress, re, sqlite3, shutil, tempfile, os, struct, secrets, hmac
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .controller import Controller
from .remote import RemoteAccess
from . import extras
from .incoming import OSCService
from .instance import InstanceLock

HTML=Path(__file__).with_name('index.html')
REMOTE_HTML=Path(__file__).with_name('remote.html')
BRANDING=Path(__file__).resolve().parent.parent/'assets'/'branding'
# Public, immutable-purpose assets only; never map an arbitrary URL to disk.
BRAND_ROUTES={
    '/branding/logo.png':'frameguard-live-horizontal-white.png',
    '/favicon.png':'frameguard-live-icon-32.png',
    '/branding/favicon-v2.png':'frameguard-live-icon-32.png',
    '/apple-touch-icon.png':'frameguard-live-icon-256.png',
}
ICO_ROUTES=('/favicon.ico','/branding/favicon-v2.ico')

def favicon_ico():
    # Standard ICO directory with PNG-encoded images, not a PNG mislabeled as ICO.
    images=[]
    for size in (16,32,64):
        png=(BRANDING/f'frameguard-live-icon-{size}.png').read_bytes()
        if png[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack('>II',png[16:24])!=(size,size):
            raise ValueError('Invalid favicon asset')
        images.append((size,png))
    offset=6+16*len(images)
    entries=[]
    for size,png in images:
        entries.append(struct.pack('<BBBBHHII',size,size,0,0,1,32,len(png),offset))
        offset+=len(png)
    return struct.pack('<HHH',0,1,len(images))+b''.join(entries)+b''.join(png for _,png in images)

def local_dashboard_url(server):
    if not server.local_token:
        raise ValueError('Not a local dashboard server')
    return f'http://127.0.0.1:{server.server_port}/#session={server.local_token}'

def make_server(controller,port=8080,bind='127.0.0.1',remote=None):
    if remote is None and bind!='127.0.0.1':
        raise ValueError('Full-control dashboard must bind to IPv4 loopback')
    local_token=secrets.token_urlsafe(32) if remote is None else None
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(5)
        def log_message(self,*args): pass
        def respond(self,status,data,ctype='application/json; charset=utf-8',cache='no-store',cookie=None):
            if isinstance(data,dict): data=json.dumps(data,allow_nan=False).encode()
            self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control',cache); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            if cookie: self.send_header('Set-Cookie',cookie)
            self.end_headers()
            if self.command!='HEAD': self.wfile.write(data)
        def host(self): return f'{bind}:{self.server.server_port}'
        def host_ok(self): return self.headers.get('Host')==self.host()
        def local_authorized(self):
            supplied=self.headers.get('Authorization','')
            return local_token is not None and self.client_address[0]=='127.0.0.1' and hmac.compare_digest(supplied.encode('utf-8'), ('Bearer '+local_token).encode('ascii'))
        def token(self):
            try:
                cookie=SimpleCookie(self.headers.get('Cookie','')); return cookie['ndw_operator'].value if 'ndw_operator' in cookie else None
            except CookieError: return None
        def remote_status(self):
            snap=controller.snapshot(); names={c['id']:c for c in snap['show']['cameras']}
            states=[]
            for s in snap['states']:
                c=names[s['id']]; diag=s['diagnostics']
                states.append({k:s[k] for k in ('id','armed','running','health','colour','status','failures','inhibited','output','failure_reason','flash','flash_phase','elapsed')} | {'name':c['name'],'method':c['method'],'thumbnail':s['thumbnail'] if remote.previews else None,'fps':diag.get('fps'),'width':diag.get('width'),'height':diag.get('height'),'network_check':{k:v for k,v in s['network_check'].items() if k in ('status','label','checked_at')} | {'extra':{k:v for k,v in s['network_check'].get('extra',{}).items() if k in ('discovery','tcp','route','gateway')}},'network_stats':{k:v for k,v in s['network_stats'].items() if k in ('samples','latest_ms','mean_ms','min_ms','max_ms','jitter_ms','loss_pct','degraded','reasons','checked_at','interval','window_seconds','unavailable')},'diagnostics':{k:v for k,v in diag.items() if k in ('fps','width','height','frame_age','integrity')}})
            g=snap['global']; return {'name':snap['show']['name'],'states':states,'global':{k:g[k] for k in ('active','latched','armed','failed','required','met')} | {'enabled':snap['show']['global_fallback']['enabled'],'restore_configured':bool(snap['show']['global_fallback']['restore']),'result':g['result']},'alerts':{'muted':snap['alerts']['muted'],'active':len(snap['alerts']['active'])},'operator':remote.valid(self.token()),'control_available':remote.enabled,'previews':remote.previews}
        def do_HEAD(self):
            if not self.host_ok(): return self.respond(403,{'error':'Invalid host'})
            if self.path in BRAND_ROUTES or self.path in ICO_ROUTES: return self.do_GET()
            return self.respond(404,{'error':'Not found'})
        def do_GET(self):
            if not self.host_ok(): return self.respond(403,{'error':'Invalid host'})
            if self.path=='/': return self.respond(200,(REMOTE_HTML if remote else HTML).read_bytes(),'text/html; charset=utf-8')
            if self.path in ICO_ROUTES:
                try: data=favicon_ico()
                except (OSError,ValueError,struct.error): return self.respond(404,{'error':'Favicon unavailable'})
                return self.respond(200,data,'image/x-icon','no-cache')
            if self.path in BRAND_ROUTES:
                try: data=(BRANDING/BRAND_ROUTES[self.path]).read_bytes()
                except OSError: return self.respond(404,{'error':'Branding asset unavailable'})
                return self.respond(200,data,'image/png','public, max-age=3600')
            if self.path.startswith('/api/') and remote is None and not self.local_authorized(): return self.respond(403,{'error':'Local dashboard session required'})
            if self.path=='/api/status': return self.respond(200,self.remote_status() if remote else controller.snapshot())
            m=re.fullmatch(r'/api/thumbnail/([a-f0-9-]{36})/([a-f0-9]{32})',self.path)
            if m:
                if remote and not remote.previews: return self.respond(403,{'error':'Remote previews disabled'})
                try: png=controller.thumbnail(*m.groups())
                except ValueError: png=None
                if png: return self.respond(200,png,'image/png','no-store')
                return self.respond(404,{'error':'Preview unavailable'})
            return self.respond(404,{'error':'Not found'})
        def do_POST(self):
            if not self.host_ok() or self.headers.get('Origin')!=f'http://{self.host()}': return self.respond(403,{'error':'Invalid origin'})
            if remote is None and not self.local_authorized(): return self.respond(403,{'error':'Local dashboard session required'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=(8192 if remote else 2_000_000): raise ValueError('Invalid request length')
                if self.headers.get_content_type()!='application/json': raise ValueError('JSON required')
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict): raise ValueError('JSON object required')
                if remote:
                    if self.path=='/api/login':
                        token=remote.login(data.get('password'))
                        if not token: return self.respond(403,{'error':'Login unavailable or incorrect; retry after a short delay'})
                        with controller.lock: controller.log('', 'Remote operator login: '+self.client_address[0])
                        return self.respond(200,{'ok':True},cookie=f'ndw_operator={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800')
                    if self.path=='/api/logout':
                        remote.logout(self.token()); return self.respond(200,{'ok':True},cookie='ndw_operator=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
                    if not remote.valid(self.token()): return self.respond(403,{'error':'Read-only dashboard; operator login required'})
                    a=data.get('action'); cid=data.get('id')
                    if self.path=='/api/action':
                        allowed=('arm','disarm','failure','restore','reset') if cid is not None else ('arm_all','disarm_all','start_all','stop_all','global_restore','global_reset')
                        if a not in allowed: return self.respond(403,{'error':'Remote action not permitted'})
                        if data.get('confirmed') is not True: raise PermissionError('Confirm remote control action')
                        with controller.lock:
                            controller.command(a,cid,True); controller.log('',f'Remote operator {self.client_address[0]}: {a}')
                    elif self.path=='/api/alerts' and a in ('ack','mute','unmute'):
                        with controller.lock: controller.alert_command(a); controller.log('',f'Remote operator {self.client_address[0]}: audio {a}')
                    else: return self.respond(403,{'error':'Remote configuration and test commands are not permitted'})
                    return self.respond(200,{'ok':True})
                if self.path=='/api/incoming-osc/control':
                    if controller.incoming_service is None: raise ValueError('OSC service unavailable')
                    controller.incoming_service.control(data['action'],data.get('confirmed') is True); return self.respond(200,{'ok':True})
                if self.path=='/api/incoming-osc':
                    if controller.incoming_service is None: raise ValueError('OSC service unavailable')
                    controller.incoming_service.configure(data); return self.respond(200,{'ok':True})
                if self.path=='/api/library': return self.respond(200,extras.library(controller,data))
                elif self.path=='/api/sound': return self.respond(200,extras.import_sound(controller.dir,data['content']))
                elif self.path=='/api/diagnostics': return self.respond(200,extras.diagnostic_zip(controller),'application/zip')
                elif self.path=='/api/network/test': return self.respond(200,extras.manual_test(controller,data['id']))
                elif self.path=='/api/config': controller.commit(data['show'],data.get('confirmed') is True)
                elif self.path=='/api/ndi/scan': return self.respond(200,controller.discover())
                elif self.path=='/api/alerts': controller.alert_command(data['action'])
                elif self.path=='/api/action': controller.command(data['action'],data.get('id'),data.get('confirmed') is True)
                else: return self.respond(404,{'error':'Not found'})
                self.respond(200,{'ok':True})
            except PermissionError as e: self.respond(409,{'error':str(e)})
            except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as e: self.respond(400,{'error':str(e)})
            except Exception as e: self.respond(500,{'error': 'Remote operation failed' if remote else str(e)})
    server=ThreadingHTTPServer((bind,port),Handler)
    server.local_token=local_token
    return server

def default_data_dir():
    root=Path.home()/'Library'/'Application Support'
    return root/'FrameGuard Live'

def migrate_legacy(target,legacy=None):
    """Copy once, leaving old data untouched; SQLite backup includes committed WAL."""
    target=Path(target); legacy=Path(legacy) if legacy else target.parent/'NDI Watchdog'
    if target.exists() or not (legacy/'show.json').exists(): return False
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.frameguard-migration-',dir=target.parent))
    try:
        shutil.copy2(legacy/'show.json',temp/'show.json')
        if (legacy/'events.sqlite3').exists():
            with closing(sqlite3.connect(legacy/'events.sqlite3')) as source, closing(sqlite3.connect(temp/'events.sqlite3')) as dest: source.backup(dest)
        if target.exists(): return False
        os.rename(temp,target)
        return True
    finally:
        if temp.exists(): shutil.rmtree(temp)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8080); p.add_argument('--data-dir',type=Path,default=None); p.add_argument('--no-browser',action='store_true'); p.add_argument('--remote-ip',help='Explicit private IPv4 address of this Mac on trusted show LAN'); p.add_argument('--remote-control',action='store_true',help='Prompt for a session-only operator password'); p.add_argument('--remote-previews',action='store_true',help='Share enabled thumbnails with all LAN viewers'); p.add_argument('--osc-listen',type=int,default=None,help='Override saved OSC port; 0 disables for this session'); p.add_argument('--osc-bind',default='127.0.0.1'); p.add_argument('--osc-allow',action='append',default=[],help='Allowed source IPv4; repeat for each host'); a=p.parse_args()
    if (a.remote_control or a.remote_previews) and not a.remote_ip: p.error('--remote-ip required')
    if a.remote_ip:
        try: addr=ipaddress.IPv4Address(a.remote_ip)
        except ValueError: p.error('Remote IP must be an IPv4 address')
        if not any(addr in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')): p.error('Remote IP must be a specific RFC1918 private IPv4 address')
    password=None
    if a.remote_control:
        password=getpass.getpass('Remote operator password (12+ characters; HTTP is unencrypted): ')
        if len(password)<12 or len(password)>256: p.error('Password must contain 12–256 characters')
        if password!=getpass.getpass('Confirm password: '): p.error('Passwords do not match')
    if a.data_dir is None:
        a.data_dir=default_data_dir()
        if migrate_legacy(a.data_dir): print('Copied previous application configuration and logs. Original retained.',flush=True)
    try:
        with InstanceLock(a.data_dir):
            c=Controller(a.data_dir); remote_server=None; server=None; incoming=None
            try:
                override=None if a.osc_listen is None else {'enabled':bool(a.osc_listen),'bind':a.osc_bind,'port':a.osc_listen or 53010,'allow':a.osc_allow}
                incoming=OSCService(c,override); c.incoming_service=incoming
                if incoming.listener: print(f'Incoming OSC: {incoming.listener.bind}:{incoming.listener.port}',flush=True)
                elif incoming.error or incoming.config_error: print('Incoming OSC unavailable: '+(incoming.error or incoming.config_error),flush=True)
                server=make_server(c,a.port); url=f'http://127.0.0.1:{server.server_port}'
                if a.remote_ip:
                    remote_server=make_server(c,server.server_port,a.remote_ip,RemoteAccess(password,a.remote_previews)); remote_url=f'http://{a.remote_ip}:{server.server_port}'
                    c.remote_info={'url':remote_url,'control':a.remote_control,'previews':a.remote_previews}
                    threading.Thread(target=remote_server.serve_forever,daemon=True).start()
                    print(f'UNENCRYPTED trusted LAN dashboard: {remote_url} | operator login: {a.remote_control} | shared previews: {a.remote_previews}',flush=True)
                print(f'FrameGuard Live v0.13.0-dev | {url}\nData: {a.data_dir}\nCtrl+C to stop. All automatic actions start disarmed.',flush=True)
                def open_local():
                    if not webbrowser.open(local_dashboard_url(server)):
                        print('Private local access link (do not share): '+local_dashboard_url(server),flush=True)
                if a.no_browser:
                    print('Private local access link (do not share): '+local_dashboard_url(server),flush=True)
                else: threading.Timer(.5,open_local).start()
                try: server.serve_forever()
                except KeyboardInterrupt: pass
            finally:
                if remote_server: remote_server.shutdown(); remote_server.server_close()
                if server: server.server_close()
                if incoming: incoming.close()
                c.close()
    except RuntimeError as e:
        p.exit(1,str(e)+'\n')

if __name__=='__main__': main()

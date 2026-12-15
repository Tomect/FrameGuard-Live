import secrets
import sys
import argparse, json, threading, webbrowser, getpass, ipaddress, re, sqlite3, shutil, tempfile, os, struct
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .controller import Controller
from .remote import RemoteAccess, SESSION_SECONDS
from . import extras
from .incoming import OSCService
from .instance import InstanceLock

HTML=Path(__file__).with_name('index.html')
REMOTE_HTML=Path(__file__).with_name('remote.html')
DESK_ASSETS = {
    '/show.js': (HTML.with_name('show.js'), 'text/javascript; charset=utf-8'),
    '/show.css': (HTML.with_name('show.css'), 'text/css; charset=utf-8'),
}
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

def unique_object(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError('Duplicate JSON field')
        data[key] = value
    return data


def invalid_number(_value):
    raise ValueError('Invalid JSON number')


def remote_result(result):
    # Detailed OS errors may contain host, path or command information.
    if result in ('No action requested', 'External restoration acknowledged (no OSC configured)',
                  'Global failure OSC sent (unverified)', 'Global restore OSC sent (unverified)'):
        return result
    return 'Global OSC error — check the monitoring Mac'


class DashboardServer(ThreadingHTTPServer):
    """Limit LAN workers independently of the local operator and camera threads."""
    def __init__(self, address, handler, controller, remote):
        self.controller = controller
        self.remote = remote
        self.local_token = None if remote else secrets.token_urlsafe(32)
        self.slots = threading.BoundedSemaphore(32) if remote else None
        super().__init__(address, handler)
        if remote:
            with controller.lock:
                if controller.remote_access is not None:
                    super().server_close()
                    raise ValueError('A remote dashboard is already running')
                controller.remote_access = remote
                controller.remote_info = {'url': f'http://{address[0]}:{self.server_port}',
                                          'control': remote.enabled, 'previews': remote.previews}

    def process_request(self, request, client_address):
        if self.slots and not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            if self.slots:
                self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            if self.slots:
                self.slots.release()

    def _disconnect(self):
        # Use the same lock as command dispatch so queued commands cannot outlive access.
        if self.remote:
            with self.controller.lock:
                self.remote.set_locked(True)
                if self.controller.remote_access is self.remote:
                    self.controller.remote_access = None
                    self.controller.remote_info = {}

    def shutdown(self):
        self._disconnect()
        super().shutdown()

    def server_close(self):
        self._disconnect()
        super().server_close()


def make_server(controller,port=8080,bind='127.0.0.1',remote=None):
    if not remote and bind != '127.0.0.1':
        raise ValueError('The local dashboard must use IPv4 loopback')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(5)
        def log_message(self,*args): pass
        def respond(self,status,data,ctype='application/json; charset=utf-8',cache='no-store',cookie=None,nonce=None):
            if isinstance(data,dict): data=json.dumps(data,allow_nan=False).encode()
            self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control',cache); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer')
            scripts = f"'nonce-{nonce}'" if nonce else "'none'"
            self.send_header('Content-Security-Policy', f"default-src 'none'; script-src {scripts}; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
            if cookie: self.send_header('Set-Cookie',cookie)
            self.end_headers()
            if self.command!='HEAD': self.wfile.write(data)
        def host(self): return f'{bind}:{self.server.server_port}'
        def host_ok(self):
            return self.headers.get_all('Host') == [self.host()]
        def local_authorized(self):
            headers = self.headers.get_all('Authorization', [])
            return (self.server.local_token is not None and self.client_address[0] == '127.0.0.1'
                    and len(headers) == 1 and secrets.compare_digest(
                        headers[0].encode('utf-8'), ('Bearer ' + self.server.local_token).encode('ascii')))

        def token(self):
            if len(self.headers.get_all('Cookie', [])) != 1: return None
            try:
                cookie=SimpleCookie(self.headers.get('Cookie','')); return cookie['ndw_operator'].value if 'ndw_operator' in cookie else None
            except CookieError: return None
        def remote_status(self):
            snap = controller.snapshot()
            cameras = {c['id']:c for c in snap['show']['cameras']}
            states = []
            for state in snap['states']:
                camera = cameras[state['id']]
                diag = state['diagnostics']
                network = state['network_check']
                public = {key:state[key] for key in (
                    'id', 'armed', 'running', 'health', 'colour', 'status', 'failures',
                    'inhibited', 'output', 'failure_reason', 'flash', 'flash_phase', 'elapsed',
                    'observation_warning', 'worker_fault')}
                public.update(
                    name=camera['name'], method=camera['method'], enabled=camera['enabled'],
                    thumbnail=state['thumbnail'] if remote.previews else None,
                    fps=diag.get('fps'), width=diag.get('width'), height=diag.get('height'),
                    network_check={k:v for k,v in network.items() if k in ('status','label','checked_at')},
                    network_stats={k:v for k,v in state['network_stats'].items() if k in (
                        'samples','latest_ms','mean_ms','min_ms','max_ms','jitter_ms','loss_pct',
                        'degraded','reasons','checked_at','interval','window_seconds','unavailable')},
                    diagnostics={k:v for k,v in diag.items() if k in (
                        'fps','width','height','frame_age','integrity')})
                public['network_check']['extra'] = {k:v for k,v in network.get('extra',{}).items()
                                                    if k in ('discovery','tcp','route','gateway')}
                states.append(public)
            operator = remote.valid(self.token())
            locked = remote.status()['locked']
            alerts = {'muted':snap['alerts']['muted'], 'active':len(snap['alerts']['active'])}
            if operator:
                alerts['episodes'] = snap['alerts']['episodes']
            g = snap['global']
            fallback = snap['show']['global_fallback']
            return {
                'name':snap['show']['name'], 'states':states, 'alerts':alerts,
                'global':{k:g[k] for k in ('active','latched','armed','failed','required','met')} | {
                    'enabled':fallback['enabled'], 'restore_configured':bool(fallback['restore']),
                    'result':remote_result(g['result'])},
                'operator':operator, 'control_available':remote.enabled and not locked,
                'control_locked':remote.enabled and locked, 'previews':remote.previews}

        def do_HEAD(self):
            if not self.host_ok(): return self.respond(403,{'error':'Invalid host'})
            if self.path in BRAND_ROUTES or self.path in ICO_ROUTES or self.path in DESK_ASSETS: return self.do_GET()
            return self.respond(404,{'error':'Not found'})
        def do_GET(self):
            if not self.host_ok(): return self.respond(403,{'error':'Invalid host'})
            if self.path=='/':
                nonce = secrets.token_urlsafe(24)
                page = (REMOTE_HTML if remote else HTML).read_bytes().replace(b'__FRAMEGUARD_NONCE__', nonce.encode())
                return self.respond(200, page, 'text/html; charset=utf-8', nonce=nonce)
            if self.path in DESK_ASSETS:
                path, content_type = DESK_ASSETS[self.path]
                try:
                    content = path.read_bytes()
                except OSError:
                    return self.respond(404, {'error':'Dashboard resource unavailable'})
                return self.respond(200, content, content_type)
            if self.path in ICO_ROUTES:
                try: data=favicon_ico()
                except (OSError,ValueError,struct.error): return self.respond(404,{'error':'Favicon unavailable'})
                return self.respond(200,data,'image/x-icon','no-cache')
            if self.path in BRAND_ROUTES:
                try: data=(BRANDING/BRAND_ROUTES[self.path]).read_bytes()
                except OSError: return self.respond(404,{'error':'Branding asset unavailable'})
                return self.respond(200,data,'image/png','public, max-age=3600')
            if self.path.startswith('/api/') and not remote and not self.local_authorized():
                return self.respond(403, {'error':'Local dashboard session required'})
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
            if not self.host_ok() or self.headers.get_all('Origin') != [f'http://{self.host()}']: return self.respond(403,{'error':'Invalid origin'})
            if not remote and not self.local_authorized():
                return self.respond(403, {'error':'Local dashboard session required'})
            try:
                lengths = self.headers.get_all('Content-Length', [])
                if ('Transfer-Encoding' in self.headers or len(lengths) != 1
                        or not re.fullmatch('[0-9]{1,7}', lengths[0])):
                    raise ValueError('Invalid request length')
                n = int(lengths[0])
                if not 0 < n <= (8192 if remote else 2_000_000):
                    raise ValueError('Invalid request length')
                if len(self.headers.get_all('Content-Type', [])) != 1 or self.headers.get_content_type() != 'application/json':
                    raise ValueError('JSON required')
                body = self.rfile.read(n)
                if len(body) != n:
                    raise ValueError('Incomplete request')
                data = json.loads(body.decode('utf-8'), object_pairs_hook=unique_object, parse_constant=invalid_number)
                if not isinstance(data, dict):
                    raise ValueError('JSON object required')
                if remote:
                    return self.remote_post(data)
                if self.path == '/api/marker':
                    return self.respond(200, {'stamp':controller.mark_incident()})
                if self.path=='/api/remote/control':
                    controller.remote_control(data['action'], data.get('confirmed') is True)
                    return self.respond(200, {'ok':True})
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
                elif self.path=='/api/alerts':
                    if data.get('action') == 'test' and data.get('confirmed') is not True:
                        raise PermissionError('Confirm audio test')
                    self.handle_alert(data)
                elif self.path=='/api/action': controller.command(data['action'],data.get('id'),data.get('confirmed') is True)
                else: return self.respond(404,{'error':'Not found'})
                self.respond(200,{'ok':True})
            except PermissionError as e: self.respond(409,{'error':'Confirmation required' if remote else str(e)})
            except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError) as e:
                self.respond(400,{'error':'Request rejected. Check camera and fallback status on the monitoring Mac.' if remote else str(e)})
            except Exception as e: self.respond(500,{'error': 'Remote operation failed' if remote else str(e)})

        def handle_alert(self, data):
            if data['action'] == 'ack' and 'episodes' in data:
                controller.acknowledge_alerts(data['episodes'])
            else:
                controller.alert_command(data['action'])

        def remote_post(self, data):
            token = self.token()
            if self.path == '/api/login':
                token = remote.login(data.get('password'), token)
                if not token:
                    return self.respond(403, {'error':'Sign-in unavailable or incorrect. Check with the monitoring Mac.'})
                with controller.lock:
                    if remote.valid(token):
                        controller.log('', 'Remote operator login: ' + self.client_address[0])
                cookie = f'ndw_operator={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_SECONDS}'
                return self.respond(200, {'ok':True}, cookie=cookie)
            if self.path == '/api/logout':
                with controller.lock:
                    remote.logout(token)
                return self.respond(200, {'ok':True}, cookie='ndw_operator=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            # Check authorisation immediately before dispatch, under the same
            # controller lock as local revocation. Never write to a client under it.
            with controller.lock:
                if not remote.valid(token):
                    denied = 'Read-only dashboard. Operator sign-in required.'
                else:
                    denied = self.remote_command(data)
            if denied:
                return self.respond(403, {'error':denied})
            return self.respond(200, {'ok':True})

        def remote_command(self, data):
            action, cid = data.get('action'), data.get('id')
            if self.path == '/api/action':
                allowed = (('arm','disarm','failure','restore','reset') if cid is not None else
                           ('arm_all','disarm_all','start_all','stop_all','global_restore','global_reset'))
                if action not in allowed:
                    return 'Remote action not permitted'
                if data.get('confirmed') is not True:
                    raise PermissionError('Confirm remote control action')
                controller.command(action, cid, True)
            elif self.path == '/api/alerts' and action in ('ack','mute','unmute'):
                self.handle_alert(data)
            else:
                return 'Remote configuration and test commands are not permitted'
            controller.log('', f'Remote operator {self.client_address[0]}: {action}')

    return DashboardServer((bind,port),Handler,controller,remote)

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

def open_dashboard(server):
    if not webbrowser.open(local_dashboard_url(server)):
        print('Private local access link (do not share): ' + local_dashboard_url(server), flush=True)


def reopen_on_return(server):
    """Reopen a source session without printing a token or restarting monitors."""
    # Use the file descriptor directly so a daemon never holds the buffered
    # stdin lock at interpreter shutdown.
    try:
        while True:
            line = os.read(sys.stdin.fileno(), 256)
            if not line:
                break
            if line in (b'\n', b'\r', b'\r\n'):
                open_dashboard(server)
    except (OSError, ValueError):
        return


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
                    threading.Thread(target=remote_server.serve_forever,daemon=True).start()
                    print(f'UNENCRYPTED trusted LAN dashboard: {remote_url} | operator login: {a.remote_control} | shared previews: {a.remote_previews}',flush=True)
                print(f'FrameGuard Live v0.14.0-dev | {url}\nData: {a.data_dir}\nCtrl+C to stop. All automatic actions start disarmed.',flush=True)
                if a.no_browser:
                    print('Private local access link (do not share): '+local_dashboard_url(server),flush=True)
                else:
                    threading.Timer(.5, open_dashboard, args=(server,)).start()
                    if sys.stdin and sys.stdin.isatty():
                        print('Press Return in this Terminal to reopen the local dashboard.', flush=True)
                        threading.Thread(target=reopen_on_return, args=(server,), daemon=True).start()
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

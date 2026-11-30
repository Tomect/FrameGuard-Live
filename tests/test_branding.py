"""Branding routes remain explicitly allowlisted on local and remote servers."""
import tempfile, threading, unittest, urllib.request, urllib.error
from watchdog.controller import Controller
from watchdog.remote import RemoteAccess
from watchdog.server import make_server, BRAND_ROUTES, BRANDING

class BrandingTests(unittest.TestCase):
    def test_local_and_remote_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            c=Controller(directory)
            try:
                for remote in (None,RemoteAccess()):
                    with self.subTest(remote=bool(remote)):
                        s=make_server(c,0,remote=remote)
                        threading.Thread(target=s.serve_forever,daemon=True).start()
                        base=f'http://127.0.0.1:{s.server_port}'
                        try:
                            with urllib.request.urlopen(base+'/',timeout=3) as response:
                                page=response.read()
                                for path in ('/branding/logo.png','/favicon.png','/apple-touch-icon.png'):
                                    self.assertIn(path.encode(),page)
                            for path,name in BRAND_ROUTES.items():
                                with urllib.request.urlopen(base+path,timeout=3) as response:
                                    self.assertEqual(response.headers.get_content_type(),'image/png')
                                    self.assertEqual(response.headers['X-Content-Type-Options'],'nosniff')
                                    self.assertEqual(response.read(),(BRANDING/name).read_bytes())
                            for path in ('/branding/README.md','/assets/branding/frameguard-live.icns','/branding/../server.py','/branding/%2e%2e/server.py'):
                                with self.assertRaises(urllib.error.HTTPError) as error:
                                    urllib.request.urlopen(base+path,timeout=3)
                                self.assertEqual(error.exception.code,404)
                            req=urllib.request.Request(base+'/favicon.png',headers={'Host':'invalid.example'})
                            with self.assertRaises(urllib.error.HTTPError) as error:
                                urllib.request.urlopen(req,timeout=3)
                            self.assertEqual(error.exception.code,403)
                        finally:
                            s.shutdown();s.server_close()
            finally: c.close()

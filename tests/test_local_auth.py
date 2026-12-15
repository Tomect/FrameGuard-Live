import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from watchdog.controller import Controller
from watchdog.server import make_server, local_dashboard_url
from watchdog.remote import RemoteAccess

class LocalAuthenticationTests(unittest.TestCase):
    def test_local_api_requires_capability(self):
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True)
            s=make_server(c,0)
            threading.Thread(target=s.serve_forever,daemon=True).start()
            base=f'http://127.0.0.1:{s.server_port}'
            try:
                def call(path,body=None,token=None,origin=None):
                    headers={}
                    if token is not None: headers['Authorization']='Bearer '+token
                    payload=None
                    if body is not None:
                        headers.update({'Origin':origin or base,'Content-Type':'application/json'})
                        payload=json.dumps(body).encode()
                    try:
                        with urllib.request.urlopen(urllib.request.Request(base+path,payload,headers),timeout=3) as response:
                            return response.status,response.read()
                    except urllib.error.HTTPError as exc:
                        return exc.code,exc.read()
                status,html=call('/')
                self.assertEqual(status,200)
                self.assertNotIn(s.local_token.encode(),html)
                self.assertEqual(local_dashboard_url(s),base+'/#session='+s.local_token)
                for path in ('/api/status','/api/thumbnail/'+'a'*36+'/'+'b'*32):
                    self.assertEqual(call(path)[0],403)
                    self.assertEqual(call(path,token='wrong')[0],403)
                for path in ('/api/config','/api/action','/api/alerts','/api/library','/api/sound','/api/diagnostics','/api/network/test','/api/ndi/scan','/api/incoming-osc','/api/incoming-osc/control','/api/remote/control','/api/marker'):
                    self.assertEqual(call(path,{},None)[0],403)
                self.assertEqual(call('/api/status',token=s.local_token)[0],200)
                self.assertEqual(call('/api/config',{'show':{'name':'Authenticated show'}},s.local_token)[0],200)
                self.assertEqual(call('/api/config',{'show':{}},s.local_token,'http://evil.invalid')[0],403)
                self.assertEqual(c.show['name'],'Authenticated show')
                with self.assertRaises(ValueError): make_server(c,0,'0.0.0.0')
                second=make_server(c,0)
                try: self.assertNotEqual(second.local_token,s.local_token)
                finally: second.server_close()
                remote=make_server(c,0,remote=RemoteAccess())
                try:
                    self.assertIsNone(remote.local_token)
                    with self.assertRaises(ValueError): local_dashboard_url(remote)
                finally: remote.server_close()
            finally:
                s.shutdown(); s.server_close(); c.close()

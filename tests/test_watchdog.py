import json, socket, tempfile, threading, time, unittest, urllib.request, urllib.error
from watchdog.state import CameraState
from watchdog.config import DEFAULTS, validate_camera
from watchdog.osc import packet, send
from watchdog.controller import Controller
from watchdog.server import make_server

CFG={**DEFAULTS,'timeout':2,'recovery':1,'window':120,'threshold':3}
class StateTests(unittest.TestCase):
    def setUp(self): self.s=CameraState(); self.s.observe(True,0,CFG); self.s.arm(0)
    def cycle(self,t):
        self.assertEqual(self.s.observe(False,t,CFG),[])
        self.assertEqual(self.s.observe(False,t+2,CFG),['failure'])
        self.assertEqual(self.s.observe(False,t+3,CFG),[])
        self.assertEqual(self.s.observe(True,t+4,CFG),[])
        return self.s.observe(True,t+5,CFG)
    def test_flapping(self):
        self.assertEqual(self.cycle(1),['restore']); self.assertEqual(self.cycle(10),['restore']); self.assertEqual(self.cycle(20),[])
        self.assertEqual(self.s.colour(26,CFG)[0],'purple'); self.s.prune(200,CFG); self.assertTrue(self.s.inhibited)
        self.assertEqual(self.s.manual_restore(201),['restore']); self.assertFalse(self.s.inhibited)
    def test_recovery_and_amber(self):
        self.assertEqual(self.cycle(1),['restore']); self.assertEqual(self.s.colour(7,CFG)[0],'amber'); self.assertEqual(self.s.colour(200,CFG)[0],'green')
    def test_reset_independent(self):
        self.cycle(1); self.s.manual_fail(); self.s.reset_history(); self.assertEqual(self.s.failures,[]); self.assertTrue(self.s.inhibited)
    def test_manual_restore_retains_history(self):
        self.cycle(1); self.s.manual_fail(); self.s.manual_restore(8); self.assertEqual(len(self.s.failures),1)
    def test_force_restore_while_failed(self):
        self.s.observe(False,1,CFG); self.s.observe(False,3,CFG); self.assertEqual(self.s.manual_restore(4),['restore']); self.assertEqual(self.s.observe(False,5,CFG),[]); self.assertEqual(self.s.observe(False,6,CFG),['failure'])
    def test_disarmed_health_and_arm_timeout(self):
        s=CameraState(); s.observe(False,0,CFG); self.assertEqual(s.observe(False,2,CFG),[]); self.assertEqual(s.colour(2,CFG)[0],'red'); s.arm(3); self.assertEqual(s.observe(False,4,CFG),[]); self.assertEqual(s.observe(False,5,CFG),['failure']); self.assertEqual(s.disarm(6,CFG),[])
    def test_disarm_exception(self):
        s=CameraState(); s.health='failed'; s.armed=True; self.assertEqual(s.disarm(5,CFG),['failure']); self.assertEqual(s.disarm(6,CFG),[])
    def test_auto_restore_disabled(self):
        cfg={**CFG,'auto_restore':False}; self.s.observe(False,1,cfg); self.s.observe(False,3,cfg); self.s.observe(True,4,cfg); self.assertEqual(self.s.observe(True,5,cfg),[]); self.assertEqual(self.s.colour(5,cfg),('purple','Auto restore disabled'))
    def test_transient_failure(self):
        self.s.observe(False,1,CFG); self.assertEqual(self.s.observe(True,2,CFG),[]); self.assertEqual(self.s.colour(2,CFG)[0],'green')
    def test_initially_disconnected(self):
        s=CameraState(); s.arm(0); self.assertEqual(s.observe(False,.1,CFG),[]); self.assertEqual(s.observe(False,2,CFG),['failure'])
    def test_isolation(self):
        other=CameraState(); other.observe(True,0,CFG); self.cycle(1); self.assertEqual(other.colour(10,CFG)[0],'green')
class Integration(unittest.TestCase):
    def test_osc_datagram(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as r:
            r.bind(('127.0.0.1',0)); r.settimeout(2); send('127.0.0.1',r.getsockname()[1],'/cue/9011/start'); self.assertEqual(r.recv(4096),b'/cue/9011/start\x00,\x00\x00\x00')
    def test_osc_types(self):
        self.assertEqual(packet('/x',[1,0.5,'ok',True,False]),b'/x\0\0,ifsTF\0\0'+b'\0\0\0\1?\0\0\0ok\0\0')
        with self.assertRaises(ValueError): packet('/x',[None])
    def test_validation(self):
        with self.assertRaises(ValueError): validate_camera({'name':'x','ip':'not an ip'})
    def test_http_persistence_and_security(self):
        with tempfile.TemporaryDirectory() as d:
            sent=[]; c=Controller(d,probe=lambda ip:True,sender=lambda *a:sent.append(a)); server=make_server(c,0); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start(); base=f'http://127.0.0.1:{server.server_port}'
            def post(path,body,origin=base):
                req=urllib.request.Request(base+path,json.dumps(body).encode(),{'Content-Type':'application/json','Origin':origin,'Authorization':'Bearer '+server.local_token}); return urllib.request.urlopen(req).status
            try:
                self.assertEqual(urllib.request.urlopen(base+'/').status,200)
                with self.assertRaises(urllib.error.HTTPError) as e: post('/api/config',{},'http://evil.invalid')
                self.assertEqual(e.exception.code,403)
                show={'name':'Test','cameras':[{'name':f'Cam {i}','ip':f'192.168.1.{i+1}','failure':'/fail','restore':'/restore'} for i in range(8)]}
                self.assertEqual(post('/api/config',{'show':show}),200); time.sleep(.4)
                s=c.snapshot(); self.assertEqual(len(s['states']),8); self.assertFalse(any(x['armed'] for x in s['states'])); self.assertEqual(sent,[])
                cid=s['states'][0]['id']; post('/api/action',{'action':'arm_all'}); self.assertTrue(all(x['armed'] for x in c.snapshot()['states']))
                with self.assertRaises(urllib.error.HTTPError) as e: post('/api/action',{'action':'failure','id':cid})
                self.assertEqual(e.exception.code,409); post('/api/action',{'action':'failure','id':cid,'confirmed':True}); self.assertEqual(sent[-1][2],'/fail')
                post('/api/action',{'action':'restore','id':cid}); self.assertEqual(sent[-1][2],'/restore')
                with self.assertRaises(urllib.error.HTTPError) as e: post('/api/config',{'show':{'name':'Changed','cameras':[]}})
                self.assertEqual(e.exception.code,409)
                post('/api/action',{'action':'stop_all','confirmed':True}); self.assertTrue(all(not x['running'] for x in c.snapshot()['states'])); post('/api/action',{'action':'start_all'}); self.assertTrue(all(x['running'] for x in c.snapshot()['states']))
            finally: server.shutdown(); server.server_close(); c.close()
            c2=Controller(d,probe=lambda ip:True,sender=lambda *a:sent.append(a)); self.assertEqual(len(c2.snapshot()['states']),8); self.assertFalse(any(x['armed'] for x in c2.snapshot()['states'])); c2.close()
if __name__=='__main__': unittest.main()

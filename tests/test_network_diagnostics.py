import json, queue, tempfile, threading, time, unittest, urllib.request
from unittest.mock import patch
from watchdog import ndi
from watchdog.controller import Controller
from watchdog.remote import RemoteAccess
from watchdog.server import make_server

class NetworkDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.q=queue.Queue(); self.sent=[]; self.pings=[]; self.result=True; self.block=None
        def observe(c,stop):
            while not stop.is_set():
                try: yield self.q.get(timeout=.03)
                except queue.Empty: continue
        def ping(ip):
            self.pings.append(ip)
            if self.block: self.block.wait(2)
            if isinstance(self.result,Exception): raise self.result
            return self.result
        self.patches=[patch.object(ndi,'available',return_value=True),patch.object(ndi,'observations',side_effect=observe),patch('watchdog.controller.NETWORK_CHECK_INTERVAL',.08)]
        for p in self.patches:p.start()
        self.c=Controller(self.tmp.name,probe=ping,sender=lambda *a:self.sent.append(a))
        self.c.commit({'cameras':[{'name':'Camera','method':'ndi','ndi_name':'S','ndi_address':'192.168.1.162:5963','ip':'192.168.1.12','timeout':.5,'recovery':0,'failure':'/fail','restore':'/restore'}]})
        self.cid=self.c.show['cameras'][0]['id']
    def tearDown(self):
        if self.block:self.block.set()
        self.c.close()
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    def wait(self,f):
        end=time.monotonic()+3
        while time.monotonic()<end:
            if f(): return
            time.sleep(.01)
        self.fail('Condition not reached')
    def status(self):return self.c.snapshot()['states'][0]
    def diag(self):return self.status()['network_check'].get('status')
    def healthy(self):self.q.put((True,None,{'frame_present':True},''));self.wait(lambda:self.status()['health']=='healthy')
    def missing(self):self.q.put((False,time.monotonic()-2,{'frame_present':False,'failure_reason':'Missing NDI frames'},''))
    def test_reachable_is_not_healthy_and_does_not_delay_osc(self):
        self.healthy();self.c.command('arm',self.cid);self.block=threading.Event();self.missing();self.wait(lambda:len(self.pings)>0)
        self.assertEqual(self.sent[0][2],'/fail');self.assertEqual(self.diag(),'checking');self.assertEqual(self.status()['colour'],'red');self.block.set();self.wait(lambda:self.diag()=='reachable');self.assertEqual(self.pings[0],'192.168.1.162');self.assertEqual(self.status()['colour'],'red');self.assertEqual(len(self.sent),1)
        self.healthy();self.wait(lambda:self.diag() is None);self.assertEqual([s[2] for s in self.sent],['/fail','/restore'])
    def test_repeat_change_while_disarmed(self):
        self.result=False;self.missing();self.wait(lambda:self.diag()=='no_reply');self.result=True;self.wait(lambda:self.diag()=='reachable');self.assertEqual(self.sent,[]);self.assertFalse(self.status()['armed']);self.assertGreaterEqual(len(self.pings),2)
        messages=[e['message'] for e in self.c.snapshot()['events']];self.assertTrue(any('No ping reply' in m for m in messages));self.assertTrue(any('IP reachable' in m for m in messages))
    def test_black_frame_only_does_not_ping(self):
        self.q.put((False,None,{'frame_present':True,'failure_reason':'Black video','integrity_confirmed':True},''));self.wait(lambda:self.status()['health']=='failed');time.sleep(.15);self.assertEqual(self.pings,[]);self.assertIsNone(self.diag())
    def test_late_ping_cannot_overwrite_recovered_state(self):
        self.block=threading.Event();self.missing();self.wait(lambda:len(self.pings)>0);self.healthy();self.wait(lambda:self.diag() is None);self.block.set();time.sleep(.15);self.assertIsNone(self.diag());self.assertEqual(self.status()['health'],'healthy')
    def test_ping_error_does_not_change_health(self):
        self.result=RuntimeError('ping unavailable');self.missing();self.wait(lambda:self.diag()=='error');self.assertEqual(self.status()['colour'],'red');self.assertEqual(self.sent,[])
    def test_missing_address(self):
        old_worker=next(t for t in self.c.threads if t.name.startswith('camera-'));show=self.c.show.copy();show['cameras']=[{**self.c.show['cameras'][0],'ip':'','ndi_address':''}];self.c.commit(show);old_worker.join(timeout=1);self.assertFalse(old_worker.is_alive());self.missing();self.wait(lambda:self.diag()=='no_address');self.assertEqual(self.pings,[])
    def test_remote_redacts_ip_and_error(self):
        self.result=RuntimeError('private detail 192.168.1.162');self.missing();self.wait(lambda:self.diag()=='error');server=make_server(self.c,0,remote=RemoteAccess());t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/api/status') as r: data=json.load(r)
            d=data['states'][0]['network_check'];self.assertEqual(d['status'],'error');self.assertNotIn('ip',d);self.assertNotIn('error',d);self.assertNotIn('private detail',json.dumps(data));self.assertNotIn('192.168.1.162',json.dumps(data))
        finally:server.shutdown();server.server_close();t.join()

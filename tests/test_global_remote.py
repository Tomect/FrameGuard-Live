import json, tempfile, threading, time, unittest, urllib.request, urllib.error
from unittest.mock import patch
from watchdog.controller import Controller
from watchdog.config import validate_show
from watchdog.server import make_server
from watchdog.remote import RemoteAccess

class GlobalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.sent=[]
        # Stop worker scheduling so every transition is deterministic.
        self.p=patch.object(Controller,'_worker',lambda *a:None); self.p.start()
        self.c=Controller(self.tmp.name,sender=lambda *a:self.sent.append(a))
        self.c.commit({'cameras':[{'name':f'C{i}','ip':f'192.168.1.{i+1}','failure':f'/fail/{i}','restore':f'/restore/{i}','recovery':0} for i in range(3)],'global_fallback':{'enabled':True,'count':2,'failure':'/global/fail','restore':'/global/restore','failure_args':[1]}})
        self.cams=self.c.show['cameras'];self.c.command('arm_all')
        for cam in self.cams:
            s=self.c.states[cam['id']];s.observe(True,time.monotonic(),cam)
    def tearDown(self): self.c.close();self.p.stop();self.tmp.cleanup()
    def tick(self,i,good):
        c=self.cams[i];s=self.c.states[c['id']];now=time.monotonic();prev=s.output
        if not good: s.bad_since=now-3;s.assess_from=None
        if good: s.good_since=now-1
        actions=s.observe(good,now,c);self.c._evaluate_global();self.c._automatic_actions(c,s,actions,prev)
    def addresses(self):return [x[2] for x in self.sent]
    def test_count_suppression_and_manual_rearm(self):
        self.tick(0,False);self.tick(1,False);self.tick(2,False)
        self.assertEqual(self.addresses(),['/fail/0','/global/fail']);self.assertEqual(self.sent[1][3],[1]);self.assertTrue(self.c.global_active)
        self.tick(0,True);self.tick(1,True);self.tick(2,True);self.assertEqual(len(self.sent),2);self.assertTrue(self.c.global_latched);self.assertEqual(self.c.states[self.cams[0]['id']].colour(time.monotonic(),self.cams[0])[0],'purple')
        with self.assertRaises(ValueError):self.c.command('global_reset',confirmed=True)
        with self.assertRaises(PermissionError):self.c.command('global_restore')
        self.c.command('global_restore',confirmed=True);self.assertFalse(self.c.global_active);self.assertTrue(self.c.global_latched);self.assertEqual(self.addresses()[-1],'/global/restore')
        self.tick(0,True);self.assertEqual(len(self.sent),3)
        self.c.command('global_reset',confirmed=True);self.assertFalse(self.c.global_latched)
        self.tick(0,False);self.tick(1,False);self.assertEqual(self.addresses().count('/global/fail'),2)
    def test_percentage_and_disarmed_excluded(self):
        g=self.c.show['global_fallback'];g['mode']='percentage';g['percentage']=67
        self.assertEqual(self.c._global_counts()[:3],(3,0,3));self.c.command('disarm',self.cams[2]['id']);self.assertEqual(self.c._global_counts()[:3],(2,0,2));self.tick(2,False);self.assertEqual(self.c._global_counts()[1],0)
        self.c.command('disarm_all');self.assertFalse(self.c._global_counts()[3])
    def test_no_restore_command_and_reset_guard(self):
        self.c.show['global_fallback']['restore']='';self.tick(0,False);self.tick(1,False);self.c.command('global_restore',confirmed=True);self.assertEqual(len(self.sent),2)
        with self.assertRaises(ValueError):self.c.command('global_reset',confirmed=True)
        self.tick(0,True);self.tick(1,True);self.c.command('global_reset',confirmed=True)
    def test_send_error_latches_and_restore_error_retains_active(self):
        self.c.sender=lambda *a: (_ for _ in ()).throw(OSError('test failure'))
        self.tick(0,False);self.tick(1,False);self.assertTrue(self.c.global_active);self.assertIn('error',self.c.global_result)
        with self.assertRaises(ValueError): self.c.command('global_restore',confirmed=True)
        self.assertTrue(self.c.global_active)
    def test_manual_action_and_no_replay(self):
        self.tick(0,False);self.tick(1,False);self.c.command('restore',self.cams[0]['id'],confirmed=True);self.assertEqual(self.addresses()[-1],'/restore/0');self.assertTrue(self.c.global_active)
    def test_defaults_and_validation(self):
        self.assertFalse(validate_show({})['global_fallback']['enabled'])
        for g in ({'enabled':True},{'percentage':0},{'count':1.5},{'failure':'not-osc'},{'failure_args':[1]}):
            with self.assertRaises(ValueError):validate_show({'global_fallback':g})
    def test_restart_fresh_latch(self):
        self.tick(0,False);self.tick(1,False);self.c.close();self.c=Controller(self.tmp.name,sender=lambda *a:self.sent.append(a));self.assertFalse(self.c.global_active);self.assertFalse(self.c.global_latched);self.assertFalse(any(s.armed for s in self.c.states.values()));self.assertTrue(self.c.show['global_fallback']['enabled'])

class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.sent=[];self.c=Controller(self.tmp.name,probe=lambda ip:True,sender=lambda *a:self.sent.append(a));self.c.commit({'cameras':[{'name':'Camera','ip':'192.168.1.2','failure':'/private/cue'}]});self.cid=self.c.show['cameras'][0]['id'];self.access=RemoteAccess('test-password-123');self.server=make_server(self.c,0,remote=self.access);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):self.server.shutdown();self.server.server_close();self.c.close();self.tmp.cleanup()
    def call(self,path,body=None,cookie=None,origin=None,host=None):
        headers={}; data=None
        if body is not None: headers={'Content-Type':'application/json','Origin':origin or self.base};data=json.dumps(body).encode()
        if cookie:headers['Cookie']=cookie
        if host:headers['Host']=host
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base+path,data,headers),timeout=3) as r:return r.status,r.headers,r.read()
        except urllib.error.HTTPError as e:return e.code,e.headers,e.read()
    def login(self):
        code,h,_=self.call('/api/login',{'password':'test-password-123'});self.assertEqual(code,200);self.assertIn('HttpOnly',h['Set-Cookie']);self.assertIn('SameSite=Strict',h['Set-Cookie']);return h['Set-Cookie'].split(';')[0]
    def test_read_only_and_redaction(self):
        code,_,body=self.call('/api/status');self.assertEqual(code,200);self.assertNotIn(b'/private/cue',body);self.assertNotIn(b'192.168.1.2',body);self.assertFalse(json.loads(body)['operator']);self.assertEqual(self.call('/api/action',{'action':'failure','id':self.cid,'confirmed':True})[0],403);self.assertEqual(self.sent,[]);self.assertEqual(self.call('/api/thumbnail/'+self.cid+'/'+'a'*32)[0],403)
    def test_authenticated_actions_csrf_and_config_denial(self):
        cookie=self.login();self.assertTrue(json.loads(self.call('/api/status',cookie=cookie)[2])['operator']);body={'action':'failure','id':self.cid,'confirmed':True}
        self.assertEqual(self.call('/api/action',body,cookie,origin='http://evil.invalid')[0],403);self.assertEqual(self.call('/api/action',body,cookie,host='evil.invalid')[0],403);self.assertEqual(self.call('/api/action',{**body,'confirmed':False},cookie)[0],409);self.assertEqual(self.call('/api/config',{'show':{}},cookie)[0],403);self.assertEqual(self.call('/api/action',{'action':'test_failure','id':self.cid,'confirmed':True},cookie)[0],403);self.assertEqual(self.call('/api/action',body,cookie)[0],200);self.assertEqual(self.sent[0][2],'/private/cue');self.assertEqual(self.call('/api/logout',{},cookie)[0],200);self.assertEqual(self.call('/api/action',body,cookie)[0],403)
    def test_disabled_login_and_rate_limit(self):
        self.assertIsNone(RemoteAccess().login('test-password-123'));self.assertEqual(self.call('/api/login',{'password':'wrong'})[0],403);self.assertEqual(self.call('/api/login',{'password':'test-password-123'})[0],403)

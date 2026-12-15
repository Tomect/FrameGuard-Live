import tempfile, threading, time, unittest, sys, json, urllib.request, os
from pathlib import Path
from unittest.mock import patch
from watchdog import ndi, config
from watchdog.controller import Controller
from watchdog.server import make_server
from watchdog.state import CameraState

class NativeTests(unittest.TestCase):
    def test_helper_environment_removes_loader_overrides(self):
        with patch.dict(os.environ, {'DYLD_LIBRARY_PATH':'/tmp/untrusted','DYLD_INSERT_LIBRARIES':'/tmp/untrusted.dylib','DYLD_FALLBACK_LIBRARY_PATH':'/tmp/untrusted','LD_PRELOAD':'/tmp/untrusted.so','PATH':'/usr/bin:/bin','FRAMEGUARD_TEST':'preserved'}, clear=True):
            self.assertEqual(ndi.helper_environment(), {'PATH':'/usr/bin:/bin','FRAMEGUARD_TEST':'preserved'})
    def test_report_and_address(self):
        self.assertEqual(ndi.parse_report('W,1.02,3,0.001,360,640,1'),(1.02,3,.001,360,640,True))
        self.assertEqual(ndi.source_ip('192.168.1.162:5963'),'192.168.1.162')
        self.assertEqual(ndi.source_ip('hostname:5963'),'')
        with self.assertRaises(ValueError): ndi.parse_report('W,1,2,nan,640,360,1')
    def test_legacy_and_native_config(self):
        self.assertEqual(config.validate_camera({'name':'A','ip':'192.168.1.1'})['method'],'ip')
        self.assertEqual(config.validate_camera({'name':'B','method':'ndi','ndi_name':'CAMERA1 (Camera1)'})['ip'],'')
        with self.assertRaises(ValueError): config.validate_camera({'name':'B','method':'ndi'})
    def test_rotation_sequence_one_episode(self):
        c={**config.DEFAULTS}; s=CameraState(); s.observe(True,0,c);s.arm(0)
        events=[]
        for good,t,onset in [(False,3.2,2.83),(False,4.9,2.83),(True,6.1,None),(True,7.9,None),(False,8.4,7.98),(False,12,7.98),(True,13.2,None),(False,15.2,14.82),(False,17,14.82),(True,18.4,None),(True,23.3,None),(True,23.5,None)]:
            events+=s.observe(good,t,c,onset)
        self.assertEqual(events,['failure','restore']);self.assertEqual(len(s.failures),1);self.assertEqual(s.colour(24,c)[0],'amber')
    def test_discovery_updates_disarmed_not_armed(self):
        with tempfile.TemporaryDirectory() as d, patch.object(ndi,'available',return_value=True), patch.object(ndi,'observations',side_effect=lambda c,stop: (x for x in [])), patch.object(ndi,'scan',return_value=[{'name':'S1','address':'192.168.1.7:5963','ip':'192.168.1.7'},{'name':'S2','address':'192.168.1.8:5963','ip':'192.168.1.8'}]):
            ctl=Controller(d)
            try:
                ctl.commit({'cameras':[{'name':'A','method':'ndi','ndi_name':'S1','ndi_address':'192.168.1.1:5963','ip':'192.168.1.1'},{'name':'B','method':'ndi','ndi_name':'S2','ndi_address':'192.168.1.2:5963','ip':'192.168.1.2'}]})
                cid=ctl.show['cameras'][1]['id']; ctl.command('arm',cid)
                out=ctl.discover();self.assertEqual(out['updated'],['A']);self.assertEqual(out['pending'],['B']);self.assertEqual(ctl.show['cameras'][0]['ip'],'192.168.1.7');self.assertEqual(ctl.show['cameras'][1]['ip'],'192.168.1.2');self.assertTrue(ctl.states[cid].armed)
            finally: ctl.close()
    def test_missing_helper_no_ip_substitution(self):
        with tempfile.TemporaryDirectory() as d, patch.object(ndi,'HELPER',Path(d)/'missing'):
            ctl=Controller(d,probe=lambda ip: self.fail('NDI must not ping'))
            try:
                ctl.commit({'cameras':[{'name':'A','method':'ndi','ndi_name':'S1'}]}); cid=ctl.show['cameras'][0]['id']
                with self.assertRaises(ValueError):ctl.command('arm',cid)
                ctl.command('arm_all');self.assertFalse(ctl.states[cid].armed)
            finally:ctl.close()
    def test_native_subprocess_protocol(self):
        with tempfile.TemporaryDirectory() as d:
            helper=Path(d)/'helper'; helper.write_text('#!'+sys.executable+'\nimport sys,time\nif sys.argv[1]=="scan":\n print("CAMERA1 (Camera1)\\t192.168.1.162:5963")\nelse:\n for i in range(10):\n  print(f"W,{i*.11},3,0.01,360,640,1",flush=True);time.sleep(.11)\n');helper.chmod(0o755)
            with patch.object(ndi,'HELPER',helper):
                self.assertEqual(ndi.scan()[0]['ip'],'192.168.1.162')
                stop=threading.Event(); c=config.validate_camera({'name':'A','method':'ndi','ndi_name':'CAMERA1 (Camera1)'})
                it=ndi.observations(c,stop)
                try:
                    obs=next(it)
                    for _ in range(10):
                        if obs[0]:break
                        obs=next(it)
                    self.assertTrue(obs[0]);self.assertEqual(obs[2]['width'],360)
                finally:stop.set();it.close()
    def test_scan_http(self):
        with tempfile.TemporaryDirectory() as d, patch.object(ndi,'scan',return_value=[{'name':'S','address':'192.168.1.1:5963','ip':'192.168.1.1'}]):
            c=Controller(d);server=make_server(c,0); t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_port}'
            try:
                req=urllib.request.Request(base+'/api/ndi/scan',b'{}',{'Origin':base,'Content-Type':'application/json','Authorization':'Bearer '+server.local_token});self.assertEqual(json.load(urllib.request.urlopen(req))['sources'][0]['name'],'S')
            finally:server.shutdown();server.server_close();c.close()
    def test_discovery_assignment_status(self):
        sources=[{'name':'S1','address':'192.168.1.7:5963','ip':'192.168.1.7'},
                 {'name':'S2','address':'192.168.1.8:5963','ip':'192.168.1.8'},
                 {'name':'S3','address':'192.168.1.9:5963','ip':'192.168.1.9'},
                 {'name':'S1','address':'192.168.1.10:5963','ip':'192.168.1.10'}]
        def observations(camera,stop):
            while not stop.is_set():
                yield True,None,{},''
                stop.wait(.05)
        with tempfile.TemporaryDirectory() as d, patch.object(ndi,'scan',return_value=sources), patch.object(ndi,'observations',side_effect=observations):
            ctl=Controller(d,probe=lambda ip:True)
            try:
                ctl.commit({'cameras':[{'name':'A','method':'ndi','ndi_name':'S1','ndi_address':sources[0]['address']},
                                       {'name':'B','method':'ndi','ndi_name':'S2','ndi_address':sources[1]['address'],'enabled':False}]})
                out=ctl.discover()['sources']
                self.assertTrue(out[0]['assignments'][0]['monitoring'])
                self.assertEqual(out[0]['assignments'][0]['name'],'A')
                self.assertFalse(out[1]['assignments'][0]['monitoring'])
                self.assertEqual(out[2]['assignments'],[])
                self.assertEqual(out[3]['assignments'],[])
                self.assertEqual(out[3]['identity_review'],['A'])
                ctl.command('stop_all')
                self.assertFalse(ctl.discover()['sources'][0]['assignments'][0]['monitoring'])
            finally: ctl.close()
if __name__=='__main__':unittest.main()

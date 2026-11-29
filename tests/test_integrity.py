import tempfile, time, threading, unittest, sys, shutil, subprocess
from pathlib import Path
from unittest.mock import patch
from watchdog import config, ndi
from watchdog.state import CameraState
from watchdog.controller import Controller

class IntegrityTests(unittest.TestCase):
    def cfg(self,**kw):return config.validate_camera({'name':'A','method':'ndi','ndi_name':'S',**kw})
    def test_defaults_and_validation(self):
        c=self.cfg();self.assertFalse(c['black_enabled']);self.assertFalse(c['freeze_enabled']);self.assertEqual(c['black_timeout'],3);self.assertEqual(c['freeze_timeout'],5)
        for kw in [{'black_limit':101},{'freeze_timeout':0},{'black_enabled':'true'},{'freeze_limit':float('nan')},{'method':'ip','ip':'127.0.0.1','black_enabled':True}]:
            with self.assertRaises(ValueError):self.cfg(**kw)
    def test_independent_thresholds_and_or(self):
        c=self.cfg(black_enabled=True,freeze_enabled=True,black_timeout=3,freeze_timeout=5)
        for vals,reason in [(['1','2.99','4.99','0'],''),(['1','3','4','0'],'Black video'),(['30','-1','5','0'],'Frozen video'),(['1','3','5','0'],'Black video + Frozen video'),(['-1','-1','-1','-1'],None)]:
            self.assertEqual(ndi.integrity_status(c,ndi.parse_integrity(vals)),reason)
        self.assertEqual(ndi.integrity_status(self.cfg(),None),'')
        with self.assertRaises(ValueError):ndi.parse_integrity(['nan','1','1','1'])
    def test_no_double_timeout_and_recovery(self):
        c=self.cfg(timeout=10,recovery=5);s=CameraState();s.observe(True,0,c);s.arm(0)
        self.assertEqual(s.observe(False,3,c,confirmed=True,reason='Black video'),['failure'])
        self.assertEqual(s.failure_reason,'Black video');self.assertEqual(s.observe(False,4,c,confirmed=True,reason='Frozen video'),[])
        self.assertEqual(s.observe(True,5,c),[]);self.assertEqual(s.observe(False,6,c,confirmed=True,reason='Frozen video'),[])
        self.assertEqual(s.observe(True,7,c),[]);self.assertEqual(s.observe(True,12,c),['restore']);self.assertEqual(len(s.failures),1);self.assertEqual(s.failure_reason,'')
    def test_flash_window_and_new_episode(self):
        c=self.cfg(timeout=2,recovery=0);s=CameraState();s.observe(False,0,c);s.observe(False,2,c)
        self.assertTrue(s.flash(2));self.assertTrue(s.flash(31.999));self.assertFalse(s.flash(32));self.assertFalse(s.armed)
        s.observe(True,33,c);s.observe(True,33.1,c);self.assertFalse(s.flash(33.1));s.observe(False,34,c);s.observe(False,36,c);self.assertTrue(s.flash(36))
        s.running=False;self.assertFalse(s.flash(37))
    def test_native_protocol_and_preview_on_content_failure(self):
        with tempfile.TemporaryDirectory() as d:
            helper=Path(d)/'helper';helper.write_text('#!'+sys.executable+'\nimport time,sys\nassert len(sys.argv)==8\nfor i in range(30):\n print("T,1,1,000000",flush=True)\n print(f"W,{i*.11},3,0.01,360,640,1,1,3.5,0,0",flush=True)\n time.sleep(.11)\n');helper.chmod(0o755)
            with patch.object(ndi,'HELPER',helper):
                c=self.cfg(black_enabled=True,thumbnail_enabled=True);stop=threading.Event();it=ndi.observations(c,stop)
                try:
                    for _ in range(20):
                        good,onset,diag,error=next(it)
                        if diag.get('integrity_confirmed'):break
                    self.assertFalse(good);self.assertTrue(diag['frame_present']);self.assertEqual(diag['failure_reason'],'Black video');self.assertIsNotNone(diag['_thumbnail']);self.assertEqual(error,'')
                finally:stop.set();it.close()
    def test_snapshot_flash_and_failed_preview(self):
        with tempfile.TemporaryDirectory() as d,patch.object(ndi,'observations',side_effect=lambda c,stop:(x for x in [])):
            ctl=Controller(d)
            try:
                ctl.commit({'cameras':[self.cfg(black_enabled=True,thumbnail_enabled=True)]});cid=ctl.show['cameras'][0]['id'];s=ctl.states[cid];s.health='failed';s.failed_at=time.monotonic();s.failure_reason='Black video';s.last_good=False;s.diagnostics={'frame_present':True};s.thumbnail=ndi.parse_thumbnail('T,1,1,000000')
                snap=ctl.snapshot()['states'][0];self.assertTrue(snap['flash']);self.assertEqual(snap['failure_reason'],'Black video');self.assertEqual(snap['thumbnail'],s.thumbnail['token']);s.failed_at-=31;self.assertFalse(ctl.snapshot()['states'][0]['flash']);s.diagnostics['frame_present']=False;self.assertIsNone(ctl.snapshot()['states'][0]['thumbnail'])
            finally:ctl.close()
    def test_native_pixel_algorithm(self):
        compiler=shutil.which('clang++') or shutil.which('g++')
        if not compiler:self.skipTest('C++ compiler not installed')
        root=Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'test'
            subprocess.run([compiler,'-std=c++17','-Wall','-Wextra','-I'+str(root/'ndi_probe'),str(root/'tests/integrity_test.cpp'),'-o',str(out)],check=True,capture_output=True)
            subprocess.run([str(out)],check=True,capture_output=True)

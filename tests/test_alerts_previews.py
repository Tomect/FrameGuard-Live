import json, tempfile, threading, time, unittest, urllib.request, urllib.error, struct, zlib
from unittest.mock import patch
from watchdog import ndi, config
from watchdog.alerts import Alerts
from watchdog.controller import Controller
from watchdog.server import make_server

class FakePlayback:
    def __init__(self): self.returncode=None
    def poll(self): return self.returncode
    def kill(self): self.returncode=0
    def wait(self,timeout=None): return self.returncode

class Features(unittest.TestCase):
    def wait(self, pred, seconds=3):
        end=time.monotonic()+seconds
        while not pred() and time.monotonic()<end: time.sleep(.025)
        self.assertTrue(pred())
    def test_config_migration_and_validation(self):
        show=config.validate_show({'cameras':[{'name':'A','ip':'127.0.0.1'}]})
        self.assertEqual(show['audio'],{'mode':'off','interval':10.,'sound':'default','volume':100.})
        self.assertFalse(show['cameras'][0]['thumbnail_enabled'])
        self.assertTrue(show['cameras'][0]['audible'])
        for raw in [{'audio':{'mode':'invalid'}},{'audio':{'interval':0}},{'cameras':[{'name':'A','ip':'127.0.0.1','thumbnail_interval':0}]}]:
            with self.assertRaises(ValueError): config.validate_show(raw)
    def test_png_pixels_and_invalid_data(self):
        t=ndi.parse_thumbnail('T,2,1,ff000000ff00'); p=t['png']; self.assertEqual(p[:8],b'\x89PNG\r\n\x1a\n')
        n=struct.unpack('!I',p[8:12])[0]; self.assertEqual(struct.unpack('!II',p[16:24]),(2,1)); i=8+n+12
        n=struct.unpack('!I',p[i:i+4])[0]; self.assertEqual(zlib.decompress(p[i+8:i+8+n]),b'\x00\xff\x00\x00\x00\xff\x00')
        for line in ['T,161,1,00','T,1,1,xx0000','T,1,1,00']:
            with self.assertRaises(ValueError): ndi.parse_thumbnail(line)
    def test_once_ack_mute_and_test(self):
        plays=[]
        def play(*a,**k): p=FakePlayback();plays.append(p);return p
        with patch('watchdog.alerts.subprocess.Popen',side_effect=play):
            a=Alerts({'mode':'once','interval':2})
            try:
                a.trigger('A');self.wait(lambda:len(plays)==1);plays[0].returncode=0;time.sleep(.25);self.assertEqual(len(plays),1)
                a.command('ack');self.assertEqual(a.snapshot()['active'],[]);a.command('mute');a.trigger('B');time.sleep(.2);self.assertEqual(len(plays),1)
                a.command('unmute');time.sleep(.2);self.assertEqual(len(plays),1);a.command('test');self.wait(lambda:len(plays)==2)
                a.command('mute');self.wait(lambda:plays[-1].poll() is not None)
            finally:a.close()
    def test_spoken_failure_reasons(self):
        with patch('watchdog.alerts.subprocess.Popen',return_value=FakePlayback()):
            a=Alerts({'mode':'repeat','interval':2,'sound':'spoken'})
            try:
                with a.lock:
                    a.trigger('A','Stage left','Missing NDI frames')
                    a.trigger('B','Stage right','Black video + Frozen video')
                    a.trigger('C','Band','IP unreachable')
                    a.trigger('D','Wide','Video integrity data unavailable')
                    command=a.playback_command()
                    self.assertEqual(len(command),2)
                    self.assertEqual(command[0],'/usr/bin/say')
                    spoken=command[1]
                    self.assertEqual(spoken,'Stage left: N D I signal lost. Stage right: Black and frozen video detected. Band: IP address unreachable. Wide: Video integrity data unavailable.')
                    a.pending=False
                    a.update_reason('A','Frozen video')
                    self.assertIn('Stage left: Frozen video detected.',a.playback_command()[1])
                    self.assertFalse(a.pending)
                    a.clear('B'); self.assertNotIn('Stage right',a.playback_command()[1])
                    a.command('ack'); a.update_reason('A','Black video')
                    self.assertEqual(a.reasons,{})
                    self.assertEqual(a.playback_command(True),['/usr/bin/say','FrameGuard alert test. Example camera: N D I signal lost.'])
            finally: a.close()
    def test_repeat_and_clear(self):
        plays=[]
        def play(*a,**k): p=FakePlayback();p.returncode=0;plays.append(p);return p
        with patch('watchdog.alerts.subprocess.Popen',side_effect=play):
            a=Alerts({'mode':'repeat','interval':2})
            try:
                a.trigger('A');self.wait(lambda:len(plays)>=2,4);a.clear('A');count=len(plays);time.sleep(.3);self.assertEqual(len(plays),count);self.assertEqual(a.snapshot()['active'],[])
            finally:a.close()
    def test_thumbnail_endpoint_and_expiry(self):
        with tempfile.TemporaryDirectory() as d, patch.object(ndi,'observations',side_effect=lambda c,stop: (x for x in [])):
            ctl=Controller(d);server=make_server(ctl,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
            try:
                ctl.commit({'cameras':[{'name':'A','method':'ndi','ndi_name':'A','thumbnail_enabled':True}]});cid=ctl.show['cameras'][0]['id'];s=ctl.states[cid];s.last_good=True;s.health='healthy';s.thumbnail=ndi.parse_thumbnail('T,1,1,ff0000');token=s.thumbnail['token'];url=base+'/api/thumbnail/'+cid+'/'+token
                snap=ctl.snapshot();self.assertEqual(snap['states'][0]['thumbnail'],token);json.dumps(snap)
                # A thumbnail identifier alone must not grant access to private imagery.
                for headers in ({},{'Authorization':'Bearer invalid'}):
                    with self.assertRaises(urllib.error.HTTPError) as e:
                        urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=3)
                    self.assertEqual(e.exception.code,403)
                request=urllib.request.Request(url,headers={'Authorization':'Bearer '+server.local_token})
                with urllib.request.urlopen(request,timeout=3) as r:
                    self.assertEqual(r.headers.get_content_type(),'image/png')
                    self.assertEqual(r.headers.get('Cache-Control'),'no-store')
                    self.assertEqual(r.read(),s.thumbnail['png'])
                s.thumbnail['stamp']-=20;self.assertIsNone(ctl.snapshot()['states'][0]['thumbnail'])
                with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(request,timeout=3)
                self.assertEqual(e.exception.code,404)
                s.thumbnail=ndi.parse_thumbnail('T,1,1,ff0000');s.last_good=False;self.assertIsNone(ctl.snapshot()['states'][0]['thumbnail'])
            finally:server.shutdown();server.server_close();ctl.close()
    def test_armed_failure_audio_independent_of_osc(self):
        good=threading.Event(); good.set(); sent=[]
        with tempfile.TemporaryDirectory() as d, patch('watchdog.alerts.subprocess.Popen',side_effect=lambda *a,**k:FakePlayback()):
            ctl=Controller(d,probe=lambda ip:good.is_set(),sender=lambda *a:sent.append(a))
            try:
                ctl.commit({'audio':{'mode':'once'},'cameras':[{'name':'A','ip':'127.0.0.1','timeout':.5,'recovery':0,'failure':'/fail','restore':'/restore'}]})
                cid=ctl.show['cameras'][0]['id']
                # Health is updated before OSC and audio side effects within one
                # controller transaction. Observe only completed transactions.
                def health_is(expected):
                    with ctl.lock:
                        return ctl.states[cid].health==expected
                self.wait(lambda:health_is('healthy'))
                good.clear()
                self.wait(lambda:health_is('failed'))
                with ctl.lock:
                    self.assertEqual(ctl.alerts.snapshot()['active'],[])
                    self.assertEqual(sent,[])
                ctl.command('arm',cid)
                def failure_handled():
                    with ctl.lock:
                        return ctl.alerts.snapshot()['active']==[cid]
                self.wait(failure_handled)
                with ctl.lock:
                    self.assertEqual([x[2] for x in sent],['/fail'])
                ctl.alert_command('ack')
                with ctl.lock:
                    self.assertEqual(ctl.alerts.snapshot()['active'],[])
                    self.assertEqual(ctl.states[cid].health,'failed')
                good.set()
                self.wait(lambda:health_is('healthy'))
                with ctl.lock:
                    self.assertEqual([x[2] for x in sent],['/fail','/restore'])
                    self.assertEqual(ctl.alerts.snapshot()['active'],[])
                    self.assertEqual(ctl.states[cid].output,'Live requested')
            finally: ctl.close()

import json, queue, sqlite3, tempfile, threading, time, unittest, urllib.request, subprocess, shutil
from pathlib import Path
from unittest.mock import patch
from watchdog import config, network, ndi
from watchdog.controller import Controller
from watchdog.server import migrate_legacy, make_server
from watchdog.remote import RemoteAccess

class StatsTests(unittest.TestCase):
    def cfg(self,**kw):return config.validate_camera({'name':'Camera','ip':'127.0.0.1',**kw})
    def test_rolling_statistics_and_degradation(self):
        s=network.Samples();c=self.cfg()
        for t,v in enumerate([10,20,None,30,50]):s.add(v,t)
        d=s.snapshot(4,c);self.assertEqual(d['samples'],5);self.assertEqual(d['mean_ms'],27.5);self.assertEqual(d['jitter_ms'],15);self.assertEqual(d['loss_pct'],20);self.assertEqual(d['min_ms'],10);self.assertEqual(d['max_ms'],50);self.assertTrue(d['degraded']);self.assertEqual(d['latest_ms'],50)
        self.assertEqual(s.snapshot(305,c)['samples'],0);self.assertFalse(s.snapshot(305,c)['degraded'])
    def test_consecutive_timeouts_and_latency(self):
        s=network.Samples();c=self.cfg()
        s.add(None,0);self.assertFalse(s.snapshot(0,c)['degraded']);s.add(None,1);self.assertTrue(s.snapshot(1,c)['degraded']);self.assertIsNone(s.snapshot(1,c)['latest_ms'])
        for i in range(3):s.add(100,i+2)
        self.assertIn('High mean RTT',s.snapshot(4,c)['reasons'])
    def test_validation(self):
        c=self.cfg();self.assertTrue(c['net_enabled']);self.assertEqual(c['net_interval'],5)
        for x in ({'net_interval':0},{'net_loss':101},{'net_latency':float('nan')},{'net_enabled':'yes'}):
            with self.assertRaises(ValueError):self.cfg(**x)
    def test_ping_parsing(self):
        with patch('watchdog.network.subprocess.run') as run:
            run.return_value=subprocess.CompletedProcess([],0,'64 bytes from 127.0.0.1: icmp_seq=0 ttl=64 time=1.234 ms','');self.assertEqual(network.ping_sample('127.0.0.1'),1.234)
            run.return_value=subprocess.CompletedProcess([],2,'','');self.assertIsNone(network.ping_sample('127.0.0.1'))
            run.return_value=subprocess.CompletedProcess([],2,'','permission denied');self.assertRaises(RuntimeError,network.ping_sample,'127.0.0.1')
    def test_loss_checks_shared_scan_and_exact_endpoint(self):
        c=self.cfg(method='ndi',ndi_name='S',ndi_address='127.0.0.1:5963');checks=network.LossChecks()
        with patch.object(ndi,'scan',return_value=[{'name':'S','address':'127.0.0.1:5963'}]) as scan,patch.object(network,'port_status',return_value='TCP connection accepted') as port,patch.object(network,'route_status',return_value={'route':'Route present'}):
            self.assertEqual(checks(c,'127.0.0.1')['discovery'],'Advertised at configured address');checks(c,'127.0.0.1');self.assertEqual(scan.call_count,1);port.assert_called_with('127.0.0.1','127.0.0.1:5963')
        with patch('watchdog.network.socket.create_connection') as sock:
            self.assertEqual(network.port_status('127.0.0.1','127.0.0.2:5963'),'Not advertised');sock.assert_not_called()
    def test_route_parser(self):
        with patch('watchdog.network.platform.system',return_value='Darwin'),patch('watchdog.network.subprocess.run',return_value=subprocess.CompletedProcess([],0,'gateway: 192.168.1.1\ninterface: en0\nflags: <UP,GATEWAY>\n','')),patch.object(network,'ping_sample',return_value=2.0):
            self.assertEqual(network.route_status('192.168.2.2'),{'route':'Route present','interface':'en0','gateway':'Responds'})
    def test_migration_preserves_original_and_logs(self):
        with tempfile.TemporaryDirectory() as d:
            old=Path(d)/'NDI Watchdog';old.mkdir();(old/'show.json').write_text('{"name":"Legacy"}')
            db=sqlite3.connect(old/'events.sqlite3');db.execute('create table events (id int)');db.execute('insert into events values (7)');db.commit();db.close()
            new=Path(d)/'FrameGuard Live';self.assertTrue(migrate_legacy(new));self.assertEqual((new/'show.json').read_text(),(old/'show.json').read_text());self.assertTrue(old.exists());db=sqlite3.connect(new/'events.sqlite3');self.assertEqual(db.execute('select id from events').fetchone(),(7,));db.close()
            (new/'show.json').write_text('{"name":"New"}');self.assertFalse(migrate_legacy(new));self.assertEqual(json.loads((new/'show.json').read_text())['name'],'New')
    def test_regular_statistics_and_remote_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            sent=[]; ctl=Controller(d,probe=lambda ip:True,stats_probe=lambda ip:18.3,sender=lambda *a:sent.append(a));server=None
            try:
                ctl.commit({'cameras':[{'name':'Test','ip':'192.168.1.22','failure':'/fail'}]});cid=ctl.show['cameras'][0]['id'];end=time.monotonic()+3
                while time.monotonic()<end and not ctl.snapshot()['states'][0]['network_stats']:time.sleep(.01)
                s=ctl.snapshot()['states'][0];self.assertEqual(s['network_stats']['latest_ms'],18.3);self.assertFalse(s['armed']);self.assertEqual(sent,[])
                with ctl.lock:
                    state=ctl.states[cid];state.network_check={'status':'error','error':'private error','ip':'192.168.1.22','extra':{'interface':'en0','discovery':'Not discovered'}};state.network_stats['error']='private details'
                server=make_server(ctl,0,remote=RemoteAccess());thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/api/status') as r:data=json.load(r)
                s=data['states'][0];self.assertEqual(s['network_stats']['latest_ms'],18.3);self.assertNotIn('error',s['network_stats']);self.assertEqual(s['network_check']['extra'],{'discovery':'Not discovered'});self.assertNotIn('192.168.1.22',json.dumps(data))
                ctl.command('stop_all');self.assertEqual(ctl.snapshot()['states'][0]['network_stats'],{})
            finally:
                if server:server.shutdown();server.server_close();thread.join()
                ctl.close()
    def test_extra_checks_do_not_change_camera_state(self):
        with tempfile.TemporaryDirectory() as d:
            q=queue.Queue();sent=[];block=threading.Event();entered=threading.Event()
            def obs(c,stop):
                while not stop.is_set():
                    try:yield q.get(timeout=.03)
                    except queue.Empty:continue
            def extra(c,ip):entered.set();block.wait(2);return {'discovery':'Advertised at configured address'}
            with patch.object(ndi,'available',return_value=True),patch.object(ndi,'observations',side_effect=obs):
                ctl=Controller(d,probe=lambda ip:True,stats_probe=lambda ip:1.0,loss_probe=extra,sender=lambda *a:sent.append(a))
                try:
                    ctl.commit({'cameras':[{'name':'Test','method':'ndi','ndi_name':'S','ip':'127.0.0.1','timeout':.5,'recovery':0,'failure':'/fail','restore':'/restore'}]});cid=ctl.show['cameras'][0]['id'];q.put((True,None,{'frame_present':True},''));end=time.monotonic()+3
                    while time.monotonic()<end and ctl.snapshot()['states'][0]['health']!='healthy':time.sleep(.01)
                    ctl.command('arm',cid);q.put((False,time.monotonic()-2,{'frame_present':False,'failure_reason':'Missing NDI frames'},''));self.assertTrue(entered.wait(3));self.assertEqual([a[2] for a in sent],['/fail']);self.assertEqual(ctl.snapshot()['states'][0]['colour'],'red');q.put((True,None,{'frame_present':True},''));end=time.monotonic()+3
                    while time.monotonic()<end and ctl.snapshot()['states'][0]['health']!='healthy':time.sleep(.01)
                    self.assertEqual([a[2] for a in sent],['/fail','/restore']);block.set();time.sleep(.1);self.assertEqual(ctl.snapshot()['states'][0]['network_check'],{})
                finally:block.set();ctl.close()
    def test_dashboard_expand_logic(self):
        if not shutil.which('node'):self.skipTest('Node.js unavailable')
        root=Path(__file__).resolve().parent.parent
        for page in ['index','remote']:
            html=(root/'watchdog'/f'{page}.html').read_text();helper=html[html.index('const detailState='):html.index('function render(){')]
            code='const $=()=>({addEventListener(){}}),esc=x=>String(x??""),assert=require("assert");\n'+helper+'''
const s={id:'a',health:'healthy',network_stats:{}};
const open=()=>statDetails(s).includes(' open>');
assert(!open());s.network_stats.degraded=true;assert(open());detailState.set('a',false);assert(!open());s.health='failed';assert(open());detailState.set('a',false);assert(!open());s.health='healthy';s.network_stats.degraded=false;assert(!open());s.health='failed';assert(open());s.health='healthy';assert(open());
'''
            subprocess.run(['node','-e',code],check=True,capture_output=True)

import tempfile, unittest, socket, time, json
from watchdog import incoming, osc, config
from watchdog.controller import Controller

class Observability(unittest.TestCase):
    def test_aliases(self):
        c=config.validate_show({'cameras':[{'name':'A','ip':'127.0.0.1','osc_alias':'Stage-L'}]})
        self.assertEqual(c['cameras'][0]['osc_alias'],'stage-l')
        with self.assertRaises(ValueError): config.validate_show({'cameras':[{'name':'A','ip':'127.0.0.1','osc_alias':'a'},{'name':'B','ip':'127.0.0.1','osc_alias':'A'}]})
    def test_udp_and_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True)
            listener=None
            try:
                c.commit({'cameras':[{'name':'A','ip':'127.0.0.1','osc_alias':'a'}]})
                cid=c.show['cameras'][0]['id']
                listener=incoming.IncomingOSC(c,'127.0.0.1',0)
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
                    for p in [osc.packet('/frameguard/camera/a/arm'),osc.packet('/frameguard/camera/a/disarm'),osc.packet('/frameguard/arm',[1]),osc.packet('/frameguard/nope')]:
                        s.sendto(p,('127.0.0.1',listener.port))
                    until=time.monotonic()+3
                    while listener.snapshot()['accepted']+listener.snapshot()['rejected']<4 and time.monotonic()<until: time.sleep(.02)
                snap=listener.snapshot()
                self.assertEqual(snap['accepted'],2); self.assertEqual(snap['rejected'],2)
                self.assertFalse(c.states[cid].armed)
                self.assertEqual(len(snap['history']),4)
            finally:
                if listener: listener.close()
                c.close()
    def test_persistence_and_health(self):
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True)
            service=incoming.OSCService(c); c.incoming_service=service
            try:
                service.configure({'enabled':True,'port':53010})
                self.assertTrue(service.snapshot()['restart_required'])
                self.assertFalse(service.snapshot()['listening'])
                self.assertTrue(json.loads(service.path.read_text())['enabled'])
                c.commit({'cameras':[{'name':'A','ip':'127.0.0.1'}]})
                c.command('arm',c.show['cameras'][0]['id'])
                with self.assertRaises(PermissionError): service.configure({})
                h=c.snapshot()['system_health']
                self.assertEqual(h['workers_expected'],1)
                self.assertEqual(h['workers_alive'],1)
                c.command('stop_all',confirmed=True)
                self.assertEqual(c.snapshot()['system_health']['workers_expected'],0)
            finally: service.close(); c.close()
    def test_lan_and_reply_validation(self):
        for bad in [{'bind':'0.0.0.0'},{'bind':'192.168.1.2'},{'port':53010,'reply_port':53010},{'allow':['8.8.8.8']}]:
            with self.assertRaises(ValueError): incoming.validate_settings(bad)

    def test_reply_and_confirmation_gate(self):
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True)
            listener=None
            try:
                c.commit({'cameras':[{'name':'A','ip':'127.0.0.1','osc_alias':'a'}]})
                cid=c.show['cameras'][0]['id']
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as reply:
                    reply.bind(('127.0.0.1',0)); reply.settimeout(2)
                    listener=incoming.IncomingOSC(c,'127.0.0.1',0,reply_port=reply.getsockname()[1])
                    addr='/frameguard/camera/a/fail'
                    reply.sendto(osc.packet(addr),('127.0.0.1',listener.port))
                    data,_=reply.recvfrom(1024)
                    self.assertEqual(data,osc.packet('/frameguard/reply',['rejected',addr,'Confirm manual failure']))
                    addr='/frameguard/audio/mute'
                    reply.sendto(osc.packet(addr),('127.0.0.1',listener.port))
                    data,_=reply.recvfrom(1024)
                    self.assertEqual(data,osc.packet('/frameguard/reply',['accepted',addr,'']))
                    self.assertTrue(c.alerts.snapshot()['muted'])
                    self.assertFalse(c.states[cid].armed)
            finally:
                if listener: listener.close()
                c.close()

    def test_worker_stale_and_send_error(self):
        def fail(*args): raise OSError('test send failure')
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True,sender=fail)
            try:
                c.commit({'cameras':[{'name':'A','ip':'127.0.0.1','failure':'/test'}]})
                cid=c.show['cameras'][0]['id']
                with c.lock:
                    c.observation_times[cid]=time.monotonic()-60
                    h=c.snapshot()['system_health']
                    self.assertTrue(h['workers'][0]['stale'])
                    self.assertFalse(c.states[cid].armed)
                    c.command('test_failure',cid,confirmed=True)
                    self.assertEqual(c.snapshot()['system_health']['osc']['errors'],1)
            finally: c.close()

    def test_listener_stop_resume(self):
        with tempfile.TemporaryDirectory() as d:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as reservation:
                reservation.bind(('127.0.0.1',0)); port=reservation.getsockname()[1]
            c=Controller(d,probe=lambda ip:True)
            service=incoming.OSCService(c,{'enabled':True,'port':port}); c.incoming_service=service
            try:
                c.commit({'cameras':[{'name':'A','ip':'127.0.0.1'}]})
                cid=c.show['cameras'][0]['id']
                c.command('arm',cid)
                with self.assertRaises(PermissionError): service.control('stop')
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                    sock.sendto(osc.packet('/frameguard/audio/mute'),('127.0.0.1',port))
                    until=time.monotonic()+2
                    while service.snapshot()['accepted']<1 and time.monotonic()<until: time.sleep(.02)
                    self.assertEqual(service.snapshot()['accepted'],1)
                    service.control('stop',True)
                    self.assertTrue(service.snapshot()['paused'])
                    self.assertFalse(service.snapshot()['listening'])
                    self.assertTrue(c.states[cid].armed)
                    self.assertTrue(c.states[cid].running)
                    sock.sendto(osc.packet('/frameguard/disarm'),('127.0.0.1',port))
                    time.sleep(.1)
                    self.assertTrue(c.states[cid].armed)
                    self.assertEqual(service.snapshot()['received'],1)
                    with self.assertRaises(PermissionError): service.control('resume')
                    service.control('resume',True)
                    self.assertTrue(service.snapshot()['listening'])
                    self.assertEqual(service.snapshot()['accepted'],1)
                    sock.sendto(osc.packet('/frameguard/disarm'),('127.0.0.1',port))
                    until=time.monotonic()+2
                    while service.snapshot()['accepted']<2 and time.monotonic()<until: time.sleep(.02)
                    self.assertFalse(c.states[cid].armed)
                    self.assertEqual(service.snapshot()['accepted'],2)
                    self.assertFalse(service.path.exists())
            finally: service.close(); c.close()

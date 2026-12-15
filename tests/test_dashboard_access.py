"""Local and LAN policy checks against isolated loopback servers with fake OSC."""
import http.client
import json
import re
import tempfile
import threading
import unittest
from unittest.mock import patch

from watchdog.controller import Controller
from watchdog.incoming import dispatch
from watchdog.remote import RemoteAccess, SESSION_SECONDS
from watchdog.server import make_server, local_dashboard_url, reopen_on_return


class DashboardAccess(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.sent = []
        self.controller = Controller(directory.name, probe=lambda ip: True,
                                     sender=lambda *args: self.sent.append(args))
        self.addCleanup(self.controller.close)
        self.controller.commit({'cameras': [{'name': 'Wide', 'ip': '127.0.0.1',
                                             'failure': '/fail', 'restore': '/live'}]})
        self.cid = self.controller.show['cameras'][0]['id']
        self.access = RemoteAccess('testing-only-password')
        self.local = self.start()
        self.remote = self.start(self.access)

    def start(self, access=None):
        server = make_server(self.controller, 0, remote=access)
        thread = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        return server

    def request(self, server, path, body=None, token=None, extra=()):
        host = f'127.0.0.1:{server.server_port}'
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
        try:
            conn.putrequest('GET' if body is None else 'POST', path)
            if server is self.local:
                conn.putheader('Authorization', 'Bearer ' + server.local_token)
            if token:
                conn.putheader('Cookie', 'ndw_operator=' + token)
            for key, value in extra:
                conn.putheader(key, value)
            if body is not None:
                if not isinstance(body, bytes):
                    body = json.dumps(body).encode()
                conn.putheader('Origin', 'http://' + host)
                conn.putheader('Content-Type', 'application/json')
                conn.putheader('Content-Length', str(len(body)))
            conn.endheaders(body)
            with conn.getresponse() as response:
                return response.status, response.headers, response.read()
        finally:
            conn.close()

    def test_cli_reopen_is_local_and_does_not_change_state(self):
        self.controller.command('arm_all')
        with patch('watchdog.server.os.read', side_effect=[b'other\n', b'\n', b'']), \
                patch('watchdog.server.sys.stdin'), patch('watchdog.server.webbrowser.open') as launch:
            reopen_on_return(self.local)
            launch.assert_called_once_with(local_dashboard_url(self.local))
        self.assertTrue(self.controller.states[self.cid].armed)
        self.assertEqual(self.sent, [])

    def test_dashboard_script_policy(self):
        for server in (self.local, self.remote):
            nonces = set()
            for _ in range(2):
                status, headers, body = self.request(server, '/')
                self.assertEqual(status, 200)
                policy = headers['Content-Security-Policy']
                nonce = re.search(r"script-src 'nonce-([\w-]+)';", policy).group(1)
                nonces.add(nonce)
                self.assertIn("default-src 'none'", policy)
                self.assertIn("frame-ancestors 'none'", policy)
                self.assertEqual(headers['Cross-Origin-Resource-Policy'], 'same-origin')
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertIn(f'<script nonce="{nonce}"'.encode(), body)
                self.assertNotIn(b'__FRAMEGUARD_NONCE__', body)
                self.assertNotIn(b' onerror=', body)
            self.assertEqual(len(nonces), 2)

    def test_request_validation_before_mutation(self):
        for header, value, expected in [('Host', 'localhost', 403), ('Origin', 'null', 403),
                                        ('Content-Type', 'application/json', 400),
                                        ('Content-Length', '1', 400), ('Transfer-Encoding', 'identity', 400)]:
            result = self.request(self.local, '/api/action', {'action': 'arm_all'}, extra=[(header, value)])
            self.assertEqual(result[0], expected)
        for invalid in [b'{"action":"arm_all","action":"arm_all"}', b'{"action":"arm_all","v":NaN}',
                        b'[]', b'{"action":"arm_all","nested":{"key":1,"key":2}}']:
            self.assertEqual(self.request(self.local, '/api/action', invalid)[0], 400)
        self.assertFalse(self.controller.states[self.cid].armed)

    def test_local_listener_and_confirmations(self):
        with self.assertRaises(ValueError):
            make_server(self.controller, 0, bind='0.0.0.0')
        self.controller.command('arm_all')
        for request in [{'action': 'test_failure', 'id': self.cid},
                        {'action': 'test_restore', 'id': self.cid}, {'action': 'stop_all'}]:
            for value in (False, 1, 'true'):
                self.assertEqual(self.request(self.local, '/api/action', dict(request, confirmed=value))[0], 409)
        self.assertEqual(self.request(self.local, '/api/alerts', {'action':'test'})[0], 409)
        with self.assertRaises(PermissionError):
            dispatch(self.controller, '/frameguard/monitor/stop')
        self.assertTrue(self.controller.states[self.cid].armed)
        self.assertTrue(self.controller.states[self.cid].running)
        self.assertEqual(self.sent, [])
        self.controller.command('test_restore', self.cid, confirmed=True)
        self.assertEqual([args[2] for args in self.sent], ['/live'])
        self.controller.command('disarm_all')
        self.controller.global_latched = True
        with self.assertRaises(PermissionError):
            self.controller.command('stop_all')

    def test_local_lock_revokes_sessions_without_affecting_monitoring(self):
        self.controller.command('arm_all')
        token = self.access.login('testing-only-password')
        lock = {'action':'lock', 'confirmed':True}
        self.assertEqual(self.request(self.remote, '/api/remote/control', lock, token)[0], 403)
        self.assertEqual(self.request(self.local, '/api/remote/control', {'action':'lock'})[0], 409)
        self.assertEqual(self.controller.snapshot()['remote']['sessions'], 1)
        self.assertEqual(self.request(self.local, '/api/remote/control', lock)[0], 200)
        self.assertFalse(self.access.valid(token))
        self.assertEqual(self.controller.snapshot()['remote']['sessions'], 0)
        status = json.loads(self.request(self.remote, '/api/status', token=token)[2])
        self.assertFalse(status['operator'])
        self.assertFalse(status['control_available'])
        self.assertTrue(status['control_locked'])
        self.assertNotIn('sessions', status)
        self.assertTrue(status['states'][0]['armed'])
        self.assertTrue(status['states'][0]['running'])
        self.assertEqual(self.request(self.remote, '/api/alerts', {'action':'mute'}, token)[0], 403)
        with patch('watchdog.remote.time.monotonic', return_value=self.access.next_attempt + 1):
            self.assertIsNone(self.access.login('testing-only-password'))
        self.assertEqual(self.request(self.local, '/api/remote/control', dict(lock, action='unlock'))[0], 200)
        self.assertFalse(self.access.valid(token))
        with patch('watchdog.remote.time.monotonic', return_value=self.access.next_attempt + 1):
            self.assertTrue(self.access.login('testing-only-password'))
        self.assertEqual(self.sent, [])

    def test_remote_errors_are_sanitised(self):
        private = 'private destination and application path'
        self.controller.global_result = 'Global failure OSC send error: ' + private
        self.assertNotIn(private.encode(), self.request(self.remote, '/api/status')[2])
        self.assertIn(private.encode(), self.request(self.local, '/api/status')[2])
        token = self.access.login('testing-only-password')
        with patch.object(self.controller, 'command', side_effect=ValueError(private)):
            code, _, body = self.request(self.remote, '/api/action',
                                         {'action':'disarm_all', 'confirmed':True}, token)
            self.assertEqual(code, 400)
            self.assertNotIn(private.encode(), body)

    def test_listener_shutdown_revokes_and_detaches(self):
        token = self.access.login('testing-only-password')
        self.remote.shutdown()
        self.assertFalse(self.access.valid(token))
        self.assertEqual(self.controller.snapshot()['remote'], {})
        with self.assertRaises(ValueError):
            self.controller.remote_control('unlock', True)

    def test_inflight_login_cannot_survive_lock_and_unlock(self):
        def hashing(_password):
            self.access.set_locked(True)
            self.access.set_locked(False)
            return self.access.digest
        with patch.object(self.access, '_hash', side_effect=hashing):
            self.assertIsNone(self.access.login('testing-only-password'))
        self.assertEqual(self.access.status()['sessions'], 0)

    def test_session_rotation_and_expiry(self):
        with patch('watchdog.remote.time.monotonic', return_value=100) as clock:
            first = self.access.login('testing-only-password')
            clock.return_value += 2
            second = self.access.login('testing-only-password', first)
            self.assertFalse(self.access.valid(first))
            self.assertTrue(self.access.valid(second))
            clock.return_value += SESSION_SECONDS
            self.assertFalse(self.access.valid(second))
            self.assertEqual(self.access.status()['sessions'], 0)

    def test_episode_acknowledgement_is_scoped_and_stale_safe(self):
        c = self.controller
        # This test injects alerts directly. Replace both cameras' workers so a
        # real healthy observation cannot clear them between HTTP requests.
        with patch.object(c, '_worker', lambda camera, state, stop: stop.wait()):
            c.commit({'cameras': [dict(c.show['cameras'][0], ip='127.0.0.3'),
                                  {'name':'Close', 'ip':'127.0.0.2'}],
                      'audio':{'mode':'repeat'}})
        c.command('arm_all')
        c.alert_command('mute')
        other = c.show['cameras'][1]['id']
        c.alerts.trigger(self.cid)
        c.alerts.trigger(other)
        first = c.snapshot()['alerts']['episodes']
        status = json.loads(self.request(self.remote, '/api/status')[2])
        self.assertNotIn('episodes', status['alerts'])
        token = self.access.login('testing-only-password')
        signed = json.loads(self.request(self.remote, '/api/status', token=token)[2])
        self.assertEqual(signed['alerts']['episodes'], first)
        payload = {'action':'ack', 'episodes':{self.cid:first[self.cid]}}
        self.assertEqual(self.request(self.remote, '/api/alerts', payload)[0], 403)
        self.assertEqual(self.request(self.remote, '/api/alerts', payload, token)[0], 200)
        self.assertEqual(c.alerts.snapshot()['active'], [other])
        c.alerts.trigger(self.cid)
        # A stale acknowledgement, even for a group, leaves every new alert active.
        for invalid in (first, {}, None, 'bad', {other:None}):
            result = self.request(self.local, '/api/alerts', {'action':'ack', 'episodes':invalid})
            self.assertEqual(result[0], 400)
            self.assertEqual(set(c.alerts.snapshot()['active']), {self.cid, other})
        fresh = c.alerts.snapshot()['episodes']
        self.assertNotEqual(fresh[self.cid], first[self.cid])
        self.assertEqual(self.request(self.local, '/api/alerts', {'action':'ack','episodes':fresh})[0], 200)
        self.assertEqual(c.alerts.snapshot()['episodes'], {})
        self.assertTrue(c.alerts.muted)
        self.assertTrue(all(state.armed for state in c.states.values()))
        self.assertFalse(c.global_latched)
        self.assertEqual(self.sent, [])

    def test_legacy_ack_and_clear_discard_episode_ids(self):
        alerts = self.controller.alerts
        alerts.command('mute')
        for clear in (lambda: alerts.clear(self.cid), lambda: alerts.command('ack'),
                      lambda: alerts.configure({'mode':'off', 'interval':10})):
            alerts.configure({'mode':'repeat', 'interval':10})
            alerts.trigger(self.cid)
            self.assertIn(self.cid, alerts.snapshot()['episodes'])
            clear()
            self.assertEqual(alerts.snapshot()['episodes'], {})

    def test_stale_observation_reports_without_changing_health_or_arming(self):
        c = self.controller
        c.command('arm_all')
        with c.lock:
            c.states[self.cid].health = 'healthy'
            c.observation_times[self.cid] -= 15
            state = c.snapshot()['states'][0]
            self.assertTrue(state['worker_fault'])
            self.assertEqual(state['observation_warning'], 'Observations stale')
            self.assertEqual(state['health'], 'healthy')
            self.assertTrue(state['armed'])
        self.assertFalse(self.sent)

    def test_shared_assets_are_fixed_public_routes(self):
        for server in (self.local, self.remote):
            for path, mime in [('/show.js','text/javascript'),('/show.css','text/css')]:
                code, headers, data = self.request(server, path)
                self.assertEqual(code, 200)
                self.assertEqual(headers.get_content_type(), mime)
                self.assertNotIn(self.local.local_token.encode(), data)
                self.assertNotIn(b'/fail\x00', data)
            self.assertEqual(self.request(server, '/show.py')[0], 404)

    def test_marker_is_local_and_observational(self):
        c = self.controller
        c.command('arm_all')
        token = self.access.login('testing-only-password')
        self.assertEqual(self.request(self.remote, '/api/marker', {}, token)[0], 403)
        self.assertEqual(self.request(self.local, '/api/marker', {})[0], 200)
        event = c.snapshot()['events'][0]
        self.assertIn('Show marker · 1 armed', event['message'])
        self.assertEqual(event['show'], c.show['name'])
        self.assertTrue(c.states[self.cid].armed)
        self.assertEqual(self.sent, [])
        public = self.request(self.remote, '/api/status', token=token)[2]
        self.assertNotIn(b'Show marker', public)
        self.assertNotIn(b'preflight', public)

    def test_preflight_is_advisory(self):
        c = self.controller
        c.commit({'cameras':[{'name':'Tight', 'mode':'external', 'ip':'127.0.0.1'}],
                  'global_fallback':{'enabled':True,'count':2,'failure':'/global'}})
        findings = c.snapshot()['preflight']
        self.assertTrue(any('No failure OSC' in item['detail'] for item in findings))
        self.assertTrue(any('Auto restore' in item['detail'] for item in findings))
        self.assertTrue({'External arming','Global fallback','Audio'} <= {f['title'] for f in findings})
        self.assertFalse(c.snapshot()['states'][0]['armed'])
        self.assertFalse(c.global_latched)
        self.assertEqual(self.sent, [])

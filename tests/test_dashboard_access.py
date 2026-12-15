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

import tempfile, unittest, threading, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from watchdog.self_test import verify_dashboard, verify_runtime
from pathlib import Path
from watchdog import alerts, ndi
from watchdog.desktop_session import DesktopSession
from watchdog.controller import Controller
from watchdog.instance import InstanceLock

class DesktopSessionTests(unittest.TestCase):
    def test_lock_excludes_second_instance_and_releases(self):
        with tempfile.TemporaryDirectory() as d:
            with InstanceLock(d):
                with self.assertRaises(RuntimeError): InstanceLock(d).acquire()
            with InstanceLock(d): pass
    def test_desktop_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            s=DesktopSession(d,0,controller_factory=lambda p:Controller(p,probe=lambda ip:True))
            try:
                with self.assertRaises(RuntimeError): DesktopSession(d,0)
                with patch.dict(os.environ, {'http_proxy':'http://127.0.0.1:1','HTTP_PROXY':'http://127.0.0.1:1','NO_PROXY':''}):
                    verify_dashboard(s.server.server_port, s.server.local_token)
                with self.assertRaises(ValueError): s.start_remote('0.0.0.0')
                with self.assertRaises(ValueError): s.start_remote('192.168.1.2','short')
            finally: s.close()
            with InstanceLock(d): pass
    def test_bind_failure_releases_lock(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as other:
            s=DesktopSession(d,0)
            try:
                with self.assertRaises(OSError): DesktopSession(other,s.server.server_port)
                with InstanceLock(other): pass
            finally: s.close()

    def test_self_test_rejects_redirect(self):
        paths=[]
        class Redirect(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                paths.append(self.path)
                self.send_response(302)
                self.send_header('Location','/unexpected')
                self.end_headers()
        s=ThreadingHTTPServer(('127.0.0.1',0),Redirect)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with self.assertRaisesRegex(RuntimeError,'HTTP 302'):
                verify_dashboard(s.server_port)
            self.assertEqual(paths,['/'])
        finally:
            s.shutdown(); s.server_close()

    def test_self_test_rejects_invalid_port(self):
        for port in (0,65536,'80',True,None):
            with self.subTest(port=port), self.assertRaises(ValueError):
                verify_dashboard(port)

    def test_runtime_rejects_missing_sound(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(alerts, 'SOUND', Path(d)/'missing.wav'):
                with self.assertRaisesRegex(RuntimeError, 'alert sound is missing'):
                    verify_runtime()

    def test_runtime_rejects_missing_ndi(self):
        with patch.object(ndi, 'available', return_value=False):
            with self.assertRaisesRegex(RuntimeError, 'NDI receiver is unavailable'):
                verify_runtime(require_ndi=True)

    def test_ip_only_runtime_does_not_require_ndi(self):
        with patch.object(ndi, 'available', side_effect=AssertionError('Unexpected NDI check')):
            verify_runtime(require_ndi=False)

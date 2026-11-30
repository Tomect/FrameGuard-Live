import json, tempfile, unittest, urllib.request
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
                with urllib.request.urlopen(s.url+'/api/status',timeout=3) as response:
                    data=json.load(response)
                    self.assertEqual(data['states'],[])
                    self.assertFalse(data['global']['latched'])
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

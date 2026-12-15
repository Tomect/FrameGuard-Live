import stat
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ndi_probe.sdk_paths import check_permissions, protected_path, pin_library, LIB_NAME, system_dependency

class SDKPathTests(unittest.TestCase):
    def test_permission_requirements(self):
        for uid, mode in ((501, 0o755), (0, 0o775), (0, 0o757)):
            with self.subTest(uid=uid,mode=mode), self.assertRaises(ValueError):
                check_permissions('/SDK', SimpleNamespace(st_uid=uid,st_mode=mode))
        check_permissions('/SDK', SimpleNamespace(st_uid=0,st_mode=0o755))

    def test_relative_and_temp_paths_rejected(self):
        with self.assertRaises(ValueError):
            protected_path('libndi.dylib','library')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'libndi.dylib'
            p.touch()
            with self.assertRaises(ValueError):
                protected_path(str(p),'library')

    def test_system_dependency(self):
        self.assertTrue(system_dependency('/usr/lib/libSystem.B.dylib'))
        self.assertFalse(system_dependency('/usr/lib/../local/lib/example.dylib'))
        self.assertFalse(system_dependency('@rpath/libndi.dylib'))

    def test_library_name(self):
        for name in ('libndi.dylib','libndi.6.dylib'):
            self.assertIsNotNone(LIB_NAME.fullmatch(name))
        for name in ('libndi.fake.dylib','other.dylib','libndi.dylib.backup'):
            self.assertIsNone(LIB_NAME.fullmatch(name))

    def test_pin_and_reject_external_dependencies(self):
        lib='/Library/NDI SDK for Apple/lib/libndi.dylib'
        system='/usr/lib/libSystem.B.dylib'
        with patch('ndi_probe.sdk_paths.protected_path',return_value=Path(lib)), patch('ndi_probe.sdk_paths.dependencies',side_effect=[['@rpath/libndi.dylib',system],[system],[lib,system]]), patch('ndi_probe.sdk_paths.subprocess.run') as run, patch('ndi_probe.sdk_paths.subprocess.check_output',return_value='cmd LC_LOAD_DYLIB'):
            pin_library('/helper',lib)
            run.assert_called_once_with(['/usr/bin/install_name_tool','-change','@rpath/libndi.dylib',lib,'/helper'],check=True)
        with patch('ndi_probe.sdk_paths.protected_path',return_value=Path(lib)), patch('ndi_probe.sdk_paths.dependencies',return_value=['@rpath/libndi.dylib','/tmp/other.dylib']):
            with self.assertRaisesRegex(ValueError,'Unexpected native helper dependencies'):
                pin_library('/helper',lib)

    def test_rpath_rejected(self):
        lib='/Library/NDI SDK for Apple/lib/libndi.dylib'
        with patch('ndi_probe.sdk_paths.protected_path',return_value=Path(lib)), patch('ndi_probe.sdk_paths.dependencies',side_effect=[[lib],[],[lib]]), patch('ndi_probe.sdk_paths.subprocess.check_output',return_value='  cmd LC_RPATH\n'):
            with self.assertRaisesRegex(ValueError,'runtime search path'):
                pin_library('/helper',lib)

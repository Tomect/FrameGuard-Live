import base64, io, tempfile, unittest, wave, zipfile, socket, time
from unittest.mock import Mock
from watchdog import config, extras, osc, incoming, network
from watchdog.alerts import Alerts
from watchdog.controller import Controller

class Iteration(unittest.TestCase):
    def test_audio_validation_and_commands(self):
        a=config.validate_show({'audio':{'sound':'Glass','volume':25}})['audio']
        self.assertEqual(a['volume'],25)
        for raw in ({'sound':'/tmp/file'},{'volume':101},{'volume':float('nan')}):
            with self.assertRaises(ValueError): config.validate_show({'audio':raw})
        alerts=Alerts(a)
        try: self.assertEqual(alerts.playback_command(),['/usr/bin/afplay','-v','0.25','/System/Library/Sounds/Glass.aiff'])
        finally: alerts.close()
    def test_custom_sound(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0\0'*800)
        with tempfile.TemporaryDirectory() as d:
            sound=extras.import_sound(d,base64.b64encode(b.getvalue()).decode())['sound']
            self.assertTrue(sound.startswith('custom:'))
            a=Alerts({'mode':'off','interval':10,'sound':sound},d)
            try:self.assertTrue(a.playback_command()[-1].endswith('.wav'))
            finally:a.close()
            with self.assertRaises(ValueError):extras.import_sound(d,'not base64!')
    def test_incoming_decode_dispatch(self):
        address='/frameguard/arm'
        self.assertEqual(incoming.decode(osc.packet(address)),address)
        for bad in (b'bad',osc.packet(address,[1]),b'/bad\0\0\0\0'):
            with self.assertRaises(ValueError):incoming.decode(bad)
        c=Mock()
        incoming.dispatch(c,address)
        c.command.assert_called_once_with('arm_all',confirmed=False)
        incoming.dispatch(c,'/frameguard/global/restore')
        c.command.assert_called_with('global_restore',confirmed=False)
    def test_lan_allowlist_required(self):
        with self.assertRaises(ValueError):incoming.IncomingOSC(Mock(),'192.168.1.1',53010)
    def test_profiles_templates_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as d:
            c=Controller(d,probe=lambda ip:True)
            try:
                c.commit({'name':'Private show','cameras':[{'name':'Private camera','ip':'127.0.0.1','failure':'/private'}]})
                cid=c.show['cameras'][0]['id']
                profile=extras.library(c,{'action':'save','name':'Saved'})['id']
                template=extras.library(c,{'kind':'templates','action':'save','name':'Template','camera':cid})['id']
                settings=extras.library(c,{'kind':'templates','action':'load','id':template})['settings']
                self.assertNotIn('ip',settings);self.assertNotIn('failure',settings)
                c.command('arm',cid)
                with self.assertRaises(PermissionError):extras.library(c,{'action':'load','id':profile})
                c.command('disarm',cid)
                extras.library(c,{'action':'load','id':profile})
                self.assertEqual(c.show['name'],'Saved');self.assertFalse(c.states[cid].armed)
                with zipfile.ZipFile(io.BytesIO(extras.diagnostic_zip(c))) as z:
                    raw=b''.join(z.read(n) for n in z.namelist())
                    self.assertNotIn(b'Private camera',raw);self.assertNotIn(b'/private',raw);self.assertNotIn(b'127.0.0.1',raw)
            finally:c.close()
    def test_history_keeps_timeouts(self):
        s=network.Samples();s.add(1,1);s.add(None,2)
        c=config.validate_camera({'name':'A','ip':'127.0.0.1'})
        self.assertEqual(s.snapshot(3,c)['history'],[{'age':2,'rtt':1},{'age':1,'rtt':None}])

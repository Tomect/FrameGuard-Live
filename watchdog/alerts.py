"""Server-side audible alarms. Never blocks the camera/OSC state engine."""
import subprocess
import threading
import time
from pathlib import Path

SOUND=Path(__file__).with_name('alert.wav')

class Alerts:
    def __init__(self,settings):
        self.lock=threading.RLock(); self.settings=dict(settings); self.active=set(); self.muted=False
        self.pending=False; self.test=False; self.next_due=0.; self.error=''; self.stop=threading.Event()
        self.thread=threading.Thread(target=self._run,daemon=True,name='audio-alerts'); self.thread.start()

    def configure(self,settings):
        with self.lock:
            if self.settings!=settings:
                self.settings=dict(settings); self.pending=False; self.next_due=0.
                if settings['mode']=='off': self.active.clear()

    def trigger(self,id):
        with self.lock:
            if self.settings['mode']=='off': return
            self.active.add(id)
            if not self.muted: self.pending=True

    def clear(self,id):
        with self.lock:
            self.active.discard(id)
            if not self.active: self.pending=False

    def command(self,action):
        with self.lock:
            if action=='ack': self.active.clear(); self.pending=False
            elif action=='mute': self.muted=True; self.pending=False; self.test=False
            elif action=='unmute': self.muted=False; self.next_due=0.
            elif action=='test':
                if self.muted: raise ValueError('Unmute alerts before testing')
                self.test=True
            else: raise ValueError('Unknown alert action')

    def snapshot(self):
        with self.lock: return {'muted':self.muted,'active':sorted(self.active),'error':self.error}

    def _run(self):
        proc=None; testing=False
        try:
            while not self.stop.wait(.1):
                with self.lock:
                    now=time.monotonic(); mode=self.settings['mode']
                    if proc and proc.poll() is not None:
                        if proc.returncode: self.error='Audio playback failed (afplay). Check Mac audio output.'
                        proc=None; testing=False
                    if proc and (self.muted or (not testing and (not self.active or mode=='off'))):
                        proc.kill(); proc.wait(); proc=None; testing=False
                    due=not self.muted and (self.test or (mode!='off' and self.active and (self.pending or (mode=='repeat' and now>=self.next_due))))
                    if proc is None and due:
                        testing=self.test; self.test=False; self.pending=False; self.next_due=now+self.settings['interval']
                        try:
                            proc=subprocess.Popen(['/usr/bin/afplay',str(SOUND)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                            self.error=''
                        except OSError: self.error='Audio unavailable: macOS afplay could not start.'
        finally:
            if proc and proc.poll() is None:
                proc.kill(); proc.wait()

    def close(self):
        self.stop.set(); self.thread.join(timeout=2)

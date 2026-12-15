"""Server-side audible alarms. Never blocks the camera/OSC state engine."""
import subprocess
import threading
import time
import uuid
from pathlib import Path

SOUND=Path(__file__).with_name('alert.wav')

class Alerts:
    def __init__(self,settings,directory=None):
        self.lock=threading.RLock(); self.settings=dict(settings); self.active=set(); self.muted=False
        self.pending=False; self.test=False; self.next_due=0.; self.error=''; self.stop=threading.Event()
        self.directory=Path(directory) if directory else None; self.names={}; self.reasons={}; self.episodes={}
        self.thread=threading.Thread(target=self._run,daemon=True,name='audio-alerts'); self.thread.start()

    def configure(self,settings):
        with self.lock:
            if self.settings!=settings:
                self.settings=dict(settings); self.pending=False; self.next_due=0.
                if settings['mode']=='off': self.active.clear(); self.names.clear(); self.reasons.clear(); self.episodes.clear()

    def trigger(self,id,name=None,reason=None):
        with self.lock:
            if self.settings['mode']=='off': return
            self.episodes[id] = uuid.uuid4().hex
            self.active.add(id); self.names[id]=name or id; self.reasons[id]=reason or 'Signal unavailable'
            if not self.muted: self.pending=True

    def update_reason(self,id,reason):
        with self.lock:
            if id in self.active and reason: self.reasons[id]=reason

    def clear(self,id):
        with self.lock:
            self.episodes.pop(id, None)
            self.active.discard(id); self.names.pop(id,None); self.reasons.pop(id,None)
            if not self.active: self.pending=False

    def acknowledge(self, episodes):
        """A stale dashboard cannot silence a new incident on the same camera."""
        with self.lock:
            if not isinstance(episodes, dict) or not episodes:
                raise ValueError('Select an active alert')
            if any(not isinstance(key, str) or not isinstance(value, str)
                   or self.episodes.get(key) != value for key, value in episodes.items()):
                raise ValueError('Alerts changed. Check the current alerts and try again.')
            for key in episodes:
                self.clear(key)

    def command(self,action):
        with self.lock:
            if action=='ack': self.active.clear(); self.names.clear(); self.reasons.clear(); self.episodes.clear(); self.pending=False
            elif action=='mute': self.muted=True; self.pending=False; self.test=False
            elif action=='unmute': self.muted=False; self.next_due=0.
            elif action=='test':
                if self.muted: raise ValueError('Unmute alerts before testing')
                self.test=True
            else: raise ValueError('Unknown alert action')

    def snapshot(self):
        with self.lock: return {'muted':self.muted,'active':sorted(self.active),'episodes':dict(self.episodes),'error':self.error}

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
                            proc=subprocess.Popen(self.playback_command(testing),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                            self.error=''
                        except (OSError,ValueError) as e: self.error='Audio unavailable: '+str(e)[:150]
        finally:
            if proc and proc.poll() is None:
                proc.kill(); proc.wait()

    def playback_command(self,testing=False):
        sound=self.settings.get('sound','default')
        volume=self.settings.get('volume',100)
        if sound=='spoken':
            if testing: return ['/usr/bin/say','FrameGuard alert test. Example camera: N D I signal lost.']
            modes={'Missing NDI frames':'N D I signal lost','IP unreachable':'IP address unreachable','Black video':'Black video detected','Frozen video':'Frozen video detected','Black video + Frozen video':'Black and frozen video detected','Video integrity data unavailable':'Video integrity data unavailable','Signal unavailable':'Signal unavailable'}
            messages=[]
            for i in sorted(self.active):
                name=self.names.get(i,i)[:100]
                reason=self.reasons.get(i,'Signal unavailable')
                messages.append(name+': '+modes.get(reason,'Signal unavailable')+'.')
            return ['/usr/bin/say',' '.join(messages) or 'Camera failure: unknown camera.']
        if sound in ('Glass','Ping','Basso','Sosumi'):
            path=Path('/System/Library/Sounds')/(sound+'.aiff')
        elif sound.startswith('custom:'):
            import re
            if self.directory is None or not re.fullmatch(r'custom:[a-f0-9]{64}',sound): raise ValueError('Invalid custom sound')
            path=self.directory/'sounds'/(sound[7:]+'.wav')
            if not path.is_file(): raise ValueError('Imported sound missing; import it again')
        else: path=SOUND
        return ['/usr/bin/afplay','-v',str(volume/100),str(path)]

    def close(self):
        self.stop.set(); self.thread.join(timeout=2)

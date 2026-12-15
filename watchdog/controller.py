import datetime, json, sqlite3, threading, time, math
from pathlib import Path
from . import config, osc, monitor, ndi, network
from .state import CameraState
from .alerts import Alerts
from .health import Health
from .readiness import preflight

NETWORK_CHECK_INTERVAL = 5.0
NETWORK_LABELS = {
    'checking': 'Checking camera IP…',
    'reachable': 'IP reachable — NDI stream unavailable',
    'no_reply': 'No ping reply — possible network/device outage',
    'error': 'Ping check unavailable — diagnostic error',
    'no_address': 'Ping check unavailable — no camera IPv4 address',
}

class Controller:
    def __init__(self, directory, probe=monitor.ping, sender=osc.send, stats_probe=None, loss_probe=None):
        self.dir=Path(directory); self.dir.mkdir(parents=True,exist_ok=True)
        self.path=self.dir/'show.json'; self.lock=threading.RLock(); self.probe=probe; self.sender=sender
        self.stats_probe=stats_probe if stats_probe is not None else (network.ping_sample if probe is monitor.ping else None)
        self.loss_probe=loss_probe if loss_probe is not None else (network.LossChecks() if probe is monitor.ping else None)
        self.db=sqlite3.connect(self.dir/'events.sqlite3',check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, stamp TEXT, show TEXT, camera TEXT, message TEXT)'); self.db.commit()
        self.show=config.validate_show(json.loads(self.path.read_text())) if self.path.exists() else config.validate_show({})
        self.global_active=False; self.global_latched=False; self.global_result='No action requested'; self.remote_info={}; self.remote_access=None
        self.alerts=Alerts(self.show['audio'],self.dir); self.states={}; self.workers={}; self.threads=[]; self.closed=False
        self.camera_threads={}; self.stats_threads={}; self.observation_times={}; self.osc_counts={'sent':0,'errors':0}; self.incoming_service=None; self.health=Health()
        with self.lock:
            for c in self.show['cameras']: self._start(c)
            self.log('','Application started — automatic actions disarmed')

    def log(self,camera,message):
        stamp = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
        self.db.execute('INSERT INTO events(stamp,show,camera,message) VALUES (?,?,?,?)',
                        (stamp, self.show['name'], camera, message))
        self.db.commit()
        return stamp

    def _start(self,c,s=None):
        s=s or CameraState(running=c['enabled']); self.states[c['id']]=s
        if not c['enabled']: return
        stop=threading.Event(); self.workers[c['id']]=stop
        thread=threading.Thread(target=self._worker,args=(c,s,stop),daemon=True,name='camera-'+c['id'][:8]); self.threads=[t for t in self.threads if t.is_alive()]; self.threads.append(thread); self.camera_threads[c['id']]=thread; self.observation_times[c['id']]=time.monotonic(); thread.start()
        if self.stats_probe and c['net_enabled']:
            t=threading.Thread(target=self._stats_worker,args=(c,s,stop),daemon=True,name='stats-'+c['id'][:8]); self.threads.append(t); self.stats_threads[c['id']]=t; t.start()

    def _stats_worker(self,c,s,stop):
        ip=(ndi.source_ip(c['ndi_address']) or c['ip']) if c['method']=='ndi' else c['ip']
        samples=network.Samples()
        while not stop.is_set():
            error=''
            try:
                if not ip: raise RuntimeError('No camera IPv4 address')
                rtt=self.stats_probe(ip); samples.add(rtt,time.monotonic())
            except Exception as e: error=str(e)[:200]
            with self.lock:
                if self.closed or stop.is_set() or self.states.get(c['id']) is not s: return
                old=s.network_stats.get('degraded',False)
                stats=samples.snapshot(time.monotonic(),c)
                stats.update({'checked_at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'error':error,'interval':c['net_interval']})
                if error: stats.update(degraded=False, reasons=[], unavailable=True)
                s.network_stats=stats
                if old!=stats['degraded']: self.log(c['name'],'Network warning: '+', '.join(stats['reasons']) if stats['degraded'] else 'Network warning cleared (or measurement unavailable)')
            if stop.wait(c['net_interval']): return

    def _stop(self,id):
        self.camera_threads.pop(id,None); self.stats_threads.pop(id,None); self.observation_times.pop(id,None)
        stop=self.workers.pop(id,None)
        if stop: stop.set()
        s=self.states.pop(id,None)
        if s: self._cancel_network_check(s); s.network_stats={}
        self.alerts.clear(id)

    def _worker(self,c,s,stop):
        def ip_observations():
            while not stop.is_set():
                try: yield self.probe(c['ip']),None,{},''
                except Exception as e: yield None,None,{},str(e)
                stop.wait(.25)
        observations=ndi.observations(c,stop) if c['method']=='ndi' else ip_observations()
        try:
            for good,onset,diagnostics,error in observations:
                with self.lock:
                    if self.closed or stop.is_set() or self.states.get(c['id']) is not s: return
                    if not s.running: continue
                    self.observation_times[c['id']]=time.monotonic()
                    old_res=(s.diagnostics.get('width'),s.diagnostics.get('height'))
                    res=(diagnostics.get('width'),diagnostics.get('height'))
                    if all(res) and res!=old_res:
                        s.thumbnail=None
                        self.log(c['name'],f'NDI resolution: {res[0]} × {res[1]}')
                    thumb=diagnostics.pop('_thumbnail',None)
                    s.diagnostics=diagnostics
                    frame_present=diagnostics.get('frame_present',good)
                    if thumb and frame_present: s.thumbnail=thumb
                    if not frame_present or error: s.thumbnail=None
                    if error:
                        if s.error!=error: self.log(c['name'],'Monitoring error: '+error)
                        s.error=error; s.good_since=s.bad_since=None; s.last_good=None
                    else:
                        old=s.health; was=s.inhibited; old_reason=s.failure_reason; previous_output=s.output
                        reason=diagnostics.get('failure_reason') or ('IP unreachable' if c['method']=='ip' else 'Missing NDI frames')
                        actions=s.observe(good,time.monotonic(),c,onset=onset,confirmed=diagnostics.get('integrity_confirmed',False),reason=reason)
                        if old!=s.health: self.log(c['name'],f'Health: {old} → {s.health}'+(f' ({s.failure_reason})' if s.health=='failed' else ''))
                        elif s.health=='failed' and old_reason!=s.failure_reason: self.log(c['name'],'Failure reason: '+s.failure_reason)
                        if not was and s.inhibited: self.log(c['name'],'Automatic restoration inhibited: repeated failures')
                        self._evaluate_global()
                        self._automatic_actions(c,s,actions,previous_output)
                        if 'failure' in actions and c['audible']: self.alerts.trigger(c['id'],c['name'],s.failure_reason)
                        elif s.health=='failed' and old_reason!=s.failure_reason: self.alerts.update_reason(c['id'],s.failure_reason)
                        if s.health=='healthy': self.alerts.clear(c['id'])
                    # Diagnostic only: run after state transitions and OSC dispatch.
                    missing=(c['method']=='ndi' and not error and s.health=='failed'
                             and s.failure_reason=='Missing NDI frames' and frame_present is False)
                    self._sync_network_check(c,s,stop,missing)
        finally:
            observations.close()

    def _cancel_network_check(self,s):
        if s.network_cancel is not None: s.network_cancel.set()
        s.network_cancel=None
        s.network_check={}

    def _sync_network_check(self,c,s,stop,missing):
        # Called under the controller lock. Never perform network I/O here.
        if not missing:
            if s.network_check:
                self.log(c['name'],'NDI loss IP diagnostic ended')
                self._cancel_network_check(s)
            return
        if s.network_check: return
        # The discovered stream address is more specific than a saved manual IP.
        ip=ndi.source_ip(c['ndi_address']) or c['ip']
        if not ip:
            s.network_check={'status':'no_address','label':NETWORK_LABELS['no_address']}
            self.log(c['name'],NETWORK_LABELS['no_address']); return
        cancel=threading.Event(); s.network_cancel=cancel
        s.network_check={'status':'checking','label':NETWORK_LABELS['checking'],'ip':ip}
        t=threading.Thread(target=self._network_worker,args=(c,s,stop,cancel,ip),daemon=True,name='network-diagnostic-'+c['id'][:8])
        self.threads=[t0 for t0 in self.threads if t0.is_alive()]; self.threads.append(t); t.start()

    def _network_worker(self,c,s,stop,cancel,ip):
        while not (stop.is_set() or cancel.is_set()):
            error=''
            try:
                status='reachable' if self.probe(ip) else 'no_reply'
            except Exception as e:
                status='error'; error=str(e)[:300]
            with self.lock:
                if (self.closed or stop.is_set() or cancel.is_set()
                    or self.states.get(c['id']) is not s or s.network_cancel is not cancel): return
                previous=s.network_check.get('status'); old_extra=s.network_check.get('extra')
                s.network_check={'status':status,'label':NETWORK_LABELS[status], 'ip':ip,
                                 'checked_at':datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
                if old_extra: s.network_check['extra']=old_extra
                if error: s.network_check['error']=error
                if previous!=status:
                    self.log(c['name'],f'NDI loss IP diagnostic ({ip}): {NETWORK_LABELS[status]}'+(f' ({error})' if error else ''))
            if self.loss_probe and not cancel.is_set() and not stop.is_set():
                try: extra=self.loss_probe(c,ip)
                except Exception: extra={'discovery':'Additional checks unavailable'}
                with self.lock:
                    if self.closed or stop.is_set() or cancel.is_set() or self.states.get(c['id']) is not s or s.network_cancel is not cancel: return
                    if extra!=s.network_check.get('extra'):
                        self.log(c['name'],'NDI loss additional checks: '+', '.join(f'{k}: {v}' for k,v in extra.items()))
                    s.network_check['extra']=extra
            if cancel.wait(NETWORK_CHECK_INTERVAL): return

    def discover(self):
        sources=ndi.scan()
        with self.lock:
            # Only a unique exact identity can be automatically reassigned, and only
            # while its camera is disarmed. Other armed cameras are untouched.
            updated=[]; pending=[]
            new=json.loads(json.dumps(self.show))
            for c in new['cameras']:
                if c['method']!='ndi' or not c['ndi_name']: continue
                matches=[x for x in sources if x['name']==c['ndi_name']]
                if len(matches)!=1: continue
                src=matches[0]
                if not src['address'] or src['address']==c['ndi_address']: continue
                if self.states[c['id']].armed:
                    pending.append(c['name']); continue
                c['ndi_address']=src['address']; c['ip']=src['ip']
                updated.append(c['name'])
            if updated:
                self.commit(new,confirmed=True)
                for name in updated: self.log(name,'NDI discovery updated disarmed source address')
            # Annotate the discovered source with its exact configured identity
            # and worker state. Running a worker is not proof of healthy video.
            annotated=[]
            for src in sources:
                assignments=[]; review=[]
                unique=sum(x['name']==src['name'] for x in sources)==1
                for camera in self.show['cameras']:
                    if camera['method']!='ndi' or camera['ndi_name']!=src['name']: continue
                    endpoint=camera['ndi_address']
                    exact=bool(endpoint and src['address'] and endpoint==src['address'])
                    if not exact and not (unique and not endpoint):
                        review.append(camera['name']); continue
                    state=self.states[camera['id']]
                    worker=self.camera_threads.get(camera['id'])
                    assignments.append({'id':camera['id'],'name':camera['name'],'running':state.running,
                                        'monitoring':bool(state.running and camera['enabled'] and worker and worker.is_alive() and not state.error),
                                        'armed':state.armed,'health':state.health,'error':state.error})
                annotated.append({**src,'assignments':assignments,'identity_review':review})
            return {'sources':annotated,'updated':updated,'pending':pending,'show':self.show}

    def _global_counts(self):
        g=self.show['global_fallback']; now=time.monotonic()
        eligible=[(c,self.states[c['id']]) for c in self.show['cameras'] if c['enabled'] and self.states[c['id']].armed and self.states[c['id']].running]
        failed=sum(s.health=='failed' and not s.error and (s.assess_from is None or now-s.assess_from>=c['timeout']) for c,s in eligible)
        armed=len(eligible); required=g['count'] if g['mode']=='count' else math.ceil(armed*g['percentage']/100)
        return armed,failed,required,bool(armed and failed>=required)

    def _global_send(self,kind):
        g=self.show['global_fallback']; address=g[kind]
        if not address:
            self.global_result='External restoration acknowledged (no OSC configured)'; self.log('',self.global_result); return
        try:
            self.sender(g['osc_host'],g['osc_port'],address,g[kind+'_args'])
            self.osc_counts['sent']+=1
            self.global_result=f'Global {kind} OSC sent (unverified)'; self.log('',self.global_result+' '+address)
        except Exception as e:
            self.osc_counts['errors']+=1
            self.global_result=f'Global {kind} OSC send error: {e}'; self.log('',self.global_result); raise

    def _evaluate_global(self):
        if not self.show['global_fallback']['enabled'] or self.global_latched: return
        if self._global_counts()[3]:
            self.global_active=self.global_latched=True
            try: self._global_send('failure')
            except Exception: pass # Remain latched; operator must intervene.

    def _automatic_actions(self,c,s,actions,previous_output):
        if not actions: return
        if self.global_active:
            s.output=previous_output
            # A suppressed restore must remain explicitly pending. A suppressed
            # failure is not replayed; individual reconciliation is manual.
            s.pending=True
            for a in actions: self.log(c['name'],f'{a}: automatic OSC suppressed by global fallback')
        else: self._actions(c,s,actions)

    def _global_command(self,action,confirmed):
        if action=='global_restore':
            if not self.global_active: raise ValueError('Global fallback is not active')
            if not confirmed: raise PermissionError('Confirm global restoration; verify the audience output and individual cameras')
            try: self._global_send('restore')
            except Exception: raise ValueError(self.global_result)
            self.global_active=False
            self.log('','Global fallback released; individual suppressed actions will not be replayed')
        elif action=='global_reset':
            if self.global_active: raise ValueError('Restore or acknowledge global fallback before resetting')
            if not self.global_latched: return
            if self._global_counts()[3]: raise ValueError('Global threshold still met; recover or disarm failed cameras before reset')
            if not confirmed: raise PermissionError('Confirm global reset and rearm')
            self.global_latched=False; self.log('','Global failure latch reset; ready')
        else: raise ValueError('Unknown global fallback action')

    def _actions(self,c,s,actions,test=False):
        for action in actions:
            address=c[action]
            if not address:
                self.log(c['name'],f'{action}: no OSC command configured')
                if not test: s.output=f'{action.capitalize()} not configured'
                continue
            try:
                self.sender(c['osc_host'],c['osc_port'],address,c[action+'_args'])
                self.osc_counts['sent']+=1
                self.log(c['name'],f'{"TEST " if test else ""}{action}: OSC sent (unverified) {address} → {c["osc_host"]}:{c["osc_port"]}')
            except Exception as e:
                self.osc_counts['errors']+=1
                self.log(c['name'],f'{action}: OSC send error: {e}')
                if not test: s.output=f'{action.capitalize()} send error'

    def _camera(self,id):
        for c in self.show['cameras']:
            if c['id']==id: return c,self.states[id]
        raise ValueError('Unknown camera')

    def commit(self,raw,confirmed=False):
        new=config.validate_show(raw)
        with self.lock:
            if self.global_latched and new['global_fallback']!=self.show['global_fallback']: raise ValueError('Restore and reset global fallback before changing its settings')
            old={c['id']:c for c in self.show['cameras']}; current={c['id']:c for c in new['cameras']}
            changed={id for id in old if old[id]!=current.get(id)}
            if any(s.armed for s in self.states.values()) and new!=self.show and not confirmed: raise PermissionError('Confirm configuration changes while armed')
            config.save(self.path,new)
            for id in changed: self._stop(id)
            self.show=new
            self.alerts.configure(new['audio'])
            for id,c in current.items():
                if id not in self.states: self._start(c)
            self.log('','Configuration saved; changed cameras start disarmed')
            self._evaluate_global()

    def command(self,action,id=None,confirmed=False):
        with self.lock:
            now=time.monotonic()
            if id is None:
                if action in ('global_restore','global_reset'): return self._global_command(action,confirmed)
                if action not in ('arm_all','disarm_all','stop_all','start_all'): raise ValueError('Unknown global action')
                if action=='stop_all' and not confirmed and (self.global_latched or any(s.armed for s in self.states.values())):
                    raise PermissionError('Confirm stopping monitoring and disarming all cameras')
                for c in self.show['cameras']:
                    s=self.states[c['id']]
                    if action=='arm_all' and c['enabled'] and c['mode']=='continuous' and s.running:
                        if c['method']!='ndi' or ndi.available(): s.arm(now)
                        else: self.log(c['name'],'Not armed: NDI helper unavailable')
                    elif action=='disarm_all':
                        previous=s.output; self._automatic_actions(c,s,s.disarm(now,c),previous); self.alerts.clear(c['id'])
                    elif action=='stop_all':
                        self._stop(c['id']); s.running=False; s.armed=False; s.assess_from=None; self.states[c['id']]=s
                    elif action=='start_all' and c['enabled'] and not s.running:
                        self._stop(c['id']); s.running=True; s.health='initialising'; s.last_good=None; s.bad_since=s.good_since=None; s.error=''; self._start(c,s)
                self._evaluate_global(); self.log('',action); return
            c,s=self._camera(id)
            if action=='arm':
                if not c['enabled'] or not s.running: raise ValueError('Camera is not monitoring')
                if c['method']=='ndi' and not ndi.available(): raise ValueError('NDI helper not built; cannot arm NDI camera')
                s.arm(now)
            elif action=='disarm':
                previous=s.output; self._automatic_actions(c,s,s.disarm(now,c),previous); self.alerts.clear(c['id'])
            elif action=='failure':
                if s.health!='failed' and not confirmed: raise PermissionError('Confirm manual failure')
                self._actions(c,s,s.manual_fail())
            elif action=='restore':
                if (s.health!='healthy' or s.last_good is not True or s.error) and not confirmed: raise PermissionError('Confirm restoration without verified healthy camera')
                self._actions(c,s,s.manual_restore(now))
            elif action=='reset': s.reset_history()
            elif action in ('test_failure','test_restore'):
                if not confirmed: raise PermissionError('Confirm transmission of real test OSC')
                self._actions(c,s,[action[5:]],test=True)
            else: raise ValueError('Unknown camera action')
            self._evaluate_global(); self.log(c['name'],'Operator: '+action)

    def remote_control(self, action, confirmed=False):
        with self.lock:
            access = self.remote_access
            if not access or not access.enabled:
                raise ValueError('Remote control is not configured')
            if action not in ('lock', 'unlock'):
                raise ValueError('Unknown remote control setting')
            if confirmed is not True:
                raise PermissionError('Confirm remote control change on the monitoring Mac')
            access.set_locked(action == 'lock')
            self.log('', 'Remote control locked and sessions revoked' if action == 'lock'
                     else 'Remote operator sign-ins allowed')

    def acknowledge_alerts(self, episodes):
        with self.lock:
            self.alerts.acknowledge(episodes)
            for cid in episodes:
                camera, _ = self._camera(cid)
                self.log(camera['name'], 'Audio alert acknowledged')

    def mark_incident(self):
        """Bookmark the current state in the local log without requesting output."""
        with self.lock:
            now = time.monotonic()
            by_colour = {'red': [], 'purple': [], 'grey': []}
            for camera in self.show['cameras']:
                if not camera['enabled']:
                    continue
                state = self.states[camera['id']]
                colour, _ = state.colour(now, camera)
                if colour in by_colour:
                    by_colour[colour].append(camera['name'])
            parts = ['Show marker', f'{sum(s.armed for s in self.states.values())} armed']
            for colour, label in [('red','Failed'), ('purple','Restore pending'), ('grey','Stopped/error')]:
                if by_colour[colour]:
                    parts.append(label + ': ' + ', '.join(by_colour[colour]))
            fallback = ('active' if self.global_active else 'reset required' if self.global_latched
                        else 'ready' if self.show['global_fallback']['enabled'] else 'disabled')
            parts.append('Global ' + fallback)
            return self.log('', ' · '.join(parts))

    def alert_command(self,action):
        with self.lock:
            self.alerts.command(action)
            self.log('', 'Audio alerts: '+action)

    def _fresh_thumbnail(self,c,s,now):
        t=s.thumbnail
        if not (c['thumbnail_enabled'] and c['method']=='ndi' and s.running and not s.error and s.diagnostics.get('frame_present',s.last_good) is True and t): return None
        if now-t['stamp']>c['thumbnail_interval']+1.5: return None
        return t

    def thumbnail(self,id,token):
        with self.lock:
            c,s=self._camera(id); t=self._fresh_thumbnail(c,s,time.monotonic())
            if t and t['token']==token: return t['png']
            return None

    def ndi_available_for_health(self): return ndi.available()

    def snapshot(self):
        with self.lock:
            now=time.monotonic(); result=[]
            health = self.health.snapshot(self, now)
            workers = {worker['id']:worker for worker in health['workers']}
            for c in self.show['cameras']:
                s=self.states[c['id']]; s.prune(now,c); colour,label=s.colour(now,c)
                t=self._fresh_thumbnail(c,s,now)
                worker = workers[c['id']]
                observation = ''
                if worker['expected']:
                    if not worker['alive']:
                        observation = 'Monitor stopped unexpectedly'
                    elif worker['stale']:
                        observation = 'Observations stale'
                    elif s.error:
                        observation = 'Monitoring error'
                result.append({'observation_warning':observation, 'worker_fault':worker['fault'],
                               'thumbnail':t['token'] if t else None,'failure_reason':s.failure_reason if s.health=='failed' else '', 'flash':s.flash(now),'flash_phase':s.flash(now) and int(now-s.failed_at)%2==0,'id':c['id'],'armed':s.armed,'running':s.running,'health':s.health,'colour':colour,'status':label,'failures':len(s.failures),'inhibited':s.inhibited,'output':s.output,'error':s.error,'diagnostics':s.diagnostics,'network_check':s.network_check,'network_stats':s.network_stats,'elapsed':round(now-s.failed_at) if s.health=='failed' and s.failed_at is not None else round(now-s.recovered_at) if s.recovered_at is not None else None})
            events=[dict(zip(('stamp','show','camera','message'),r)) for r in self.db.execute('SELECT stamp,show,camera,message FROM events ORDER BY id DESC LIMIT 100')]
            armed,failed,required,met=self._global_counts()
            incoming = self.incoming_service.snapshot() if self.incoming_service else None
            alerts = self.alerts.snapshot()
            return {
                'show':self.show, 'states':result, 'events':events, 'ndi_available':ndi.available(),
                'alerts':alerts, 'system_health':health, 'incoming_osc':incoming,
                'global':{'active':self.global_active, 'latched':self.global_latched,
                          'armed':armed, 'failed':failed, 'required':required, 'met':met,
                          'result':self.global_result},
                'remote':self.remote_info | (self.remote_access.status() if self.remote_access else {}),
                'preflight':preflight(self.show, result, health, incoming, alerts,
                                      self.global_active, self.global_latched),
            }

    def close(self):
        with self.lock:
            self.closed=True
            for stop in self.workers.values(): stop.set()
            for s in self.states.values(): self._cancel_network_check(s)
            self.db.close()
        for thread in self.threads: thread.join(timeout=2)
        self.alerts.close()

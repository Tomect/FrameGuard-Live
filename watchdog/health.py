"""Local application health, observational only. No automatic OSC or rearming."""
import resource, shutil, sys, time

class Health:
    def __init__(self):
        self.started=time.monotonic(); self.last=self.started; self.cpu=time.process_time(); self.metrics={}
    def resources(self,directory,now):
        if not self.metrics or now-self.last>=5:
            cpu=time.process_time(); elapsed=now-self.last
            try: disk=shutil.disk_usage(directory).free
            except OSError: disk=None
            rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            # macOS reports bytes; Linux reports KiB. Peak, not current RSS.
            self.metrics={'cpu_pct':round(100*(cpu-self.cpu)/elapsed,1) if elapsed>=.1 else None,'peak_rss_mb':round(rss/(1048576 if sys.platform=='darwin' else 1024),1),'disk_free_bytes':disk}
            self.cpu=cpu; self.last=now
        return dict(self.metrics)
    def snapshot(self,c,now):
        workers=[]; warnings=[]
        for camera in c.show['cameras']:
            cid=camera['id']; state=c.states[cid]
            worker=c.camera_threads.get(cid); stats=c.stats_threads.get(cid)
            age=now-c.observation_times[cid] if cid in c.observation_times else None
            expected=bool(state.running and camera['enabled'])
            alive=bool(worker and worker.is_alive())
            stale=expected and (age is None or age>max(5,camera['timeout']+2))
            stats_expected=bool(expected and c.stats_probe and camera['net_enabled'])
            stats_alive=bool(stats and stats.is_alive())
            fault=expected and (not alive or stale or bool(state.error) or (stats_expected and not stats_alive))
            workers.append({'id':cid,'name':camera['name'],'expected':expected,'alive':alive,'observation_age_s':round(age,1) if age is not None else None,'stale':stale,'stats_expected':stats_expected,'stats_alive':stats_alive,'fault':fault})
            if fault: warnings.append('Monitoring fault or stale observations: '+camera['name'])
        audio_alive=c.alerts.thread.is_alive()
        if not audio_alive: warnings.append('Audio worker stopped')
        if any(camera['method']=='ndi' and camera['enabled'] and c.states[camera['id']].running for camera in c.show['cameras']) and not c.ndi_available_for_health(): warnings.append('NDI helper unavailable for configured monitoring')
        if c.alerts.snapshot().get('error'): warnings.append('Audio playback error')
        resources=self.resources(c.dir,now)
        if resources['disk_free_bytes'] is None: warnings.append('Disk space unavailable')
        elif resources['disk_free_bytes']<1024**3: warnings.append('Less than 1 GiB free disk space')
        if c.osc_counts['errors']: warnings.append('Outgoing OSC send errors recorded this session')
        if c.incoming_service:
            incoming=c.incoming_service.snapshot()
            if incoming['paused']:
                if any(s.armed for s in c.states.values()) or c.global_latched: warnings.append('Incoming OSC stopped by operator; external control unavailable')
            elif incoming['active']['enabled'] and not incoming['listening']: warnings.append('Incoming OSC listener unavailable')
            if incoming['config_error']: warnings.append('Incoming OSC configuration invalid')
        return {'uptime_s':round(now-self.started),'resources':resources,'workers':workers,'workers_expected':sum(w['expected'] for w in workers),'workers_alive':sum(w['expected'] and w['alive'] for w in workers),'audio_alive':audio_alive,'database':'accessible','ndi_available':c.ndi_available_for_health(),'osc':dict(c.osc_counts),'remote_enabled':bool(c.remote_info),'warnings':warnings}

"""Local-only profile snapshots, templates, audio import and diagnostics."""
import base64, binascii, copy, csv, hashlib, io, json, platform, sys, uuid, wave, zipfile
from pathlib import Path
from . import config, network, ndi

def import_sound(directory, encoded):
    if not isinstance(encoded,str) or len(encoded)>1_400_000: raise ValueError('WAV file too large (maximum 1 MiB)')
    try:
        raw=base64.b64decode(encoded,validate=True)
        if len(raw)>1_048_576: raise ValueError('WAV file too large')
        with wave.open(io.BytesIO(raw),'rb') as w:
            if w.getnchannels() not in (1,2) or w.getsampwidth() not in (1,2,3,4) or not 8000<=w.getframerate()<=96000 or not 0<w.getnframes()<=15*w.getframerate(): raise ValueError('Use a PCM WAV up to 15 seconds')
            if len(w.readframes(w.getnframes()))!=w.getnframes()*w.getnchannels()*w.getsampwidth(): raise ValueError('Truncated WAV')
    except (wave.Error,EOFError,binascii.Error) as e: raise ValueError('Invalid PCM WAV') from e
    digest=hashlib.sha256(raw).hexdigest(); target=Path(directory)/'sounds'; target.mkdir(exist_ok=True)
    # Content-addressed filename; no user path or shell expansion.
    path=target/(digest+'.wav')
    if not path.exists(): path.write_bytes(raw)
    return {'sound':'custom:'+digest}

def library(c,data):
    kind=data.get('kind','shows')
    if kind not in ('shows','templates'): raise ValueError('Unknown library')
    root=c.dir/kind; root.mkdir(exist_ok=True)
    action=data.get('action','list')
    with c.lock:
        if action=='list':
            items=[]
            for path in root.glob('*.json'):
                try:
                    key=str(uuid.UUID(path.stem)); item=json.loads(path.read_text())
                    items.append({'id':key,'name':item['name']})
                except (ValueError,KeyError,OSError): continue
            return {'items':sorted(items,key=lambda x:x['name'].casefold())}
        if action=='save':
            name=str(data.get('name','')).strip()
            if not 1<=len(name)<=100: raise ValueError('Name required (1–100 characters)')
            key=str(uuid.uuid4())
            if kind=='shows': value=copy.deepcopy(c.show); value['name']=name
            else:
                camera,_=c._camera(data['camera'])
                value={k:v for k,v in camera.items() if k not in ('id','name','osc_alias','ip','ndi_name','ndi_address','failure','restore','failure_args','restore_args')}
            config.save(root/(key+'.json'),{'name':name,'value':value})
            c.log('', 'Saved '+kind+' snapshot')
            return {'id':key}
        key=str(uuid.UUID(data['id'])); path=root/(key+'.json')
        if not path.is_file(): raise ValueError('Saved entry not found')
        if action=='delete':
            if data.get('confirmed') is not True: raise PermissionError('Confirm deletion')
            path.unlink(); return {'ok':True}
        item=json.loads(path.read_text())
        if action=='load' and kind=='shows':
            if any(s.armed for s in c.states.values()) or c.global_latched: raise PermissionError('Disarm and restore/reset global fallback before loading a show')
            new=config.validate_show(item['value'])
            # Force fresh operational states, including unchanged camera IDs.
            c.commit(new)
            for cid in list(c.states): c._stop(cid)
            for cam in c.show['cameras']: c._start(cam)
            c.alerts.command('ack')
            c.log('', 'Loaded saved show snapshot; all cameras disarmed')
            return {'ok':True}
        if action=='load' and kind=='templates':
            return {'settings':item['value']}
        raise ValueError('Unknown library action')

def manual_test(c,cid):
    with c.lock:
        camera,_=c._camera(cid); camera=copy.deepcopy(camera)
    ip=(ndi.source_ip(camera['ndi_address']) or camera['ip']) if camera['method']=='ndi' else camera['ip']
    if not ip: raise ValueError('No camera IPv4 address')
    result={'rtt_ms':None}
    try: result['rtt_ms']=network.ping_sample(ip)
    except (OSError,RuntimeError,ValueError) as e: result['error']=str(e)
    result.update(network.route_status(ip))
    if camera['method']=='ndi' and camera['ndi_address']: result['tcp']=network.port_status(ip,camera['ndi_address'])
    return result

def diagnostic_zip(c):
    # Deliberately omit arbitrary user text, OSC payloads, addresses, previews,
    # remote sessions and raw log messages; full event log remains local.
    with c.lock:
        snap=c.snapshot()
        cameras=[{k:cam[k] for k in ('id','method','mode','timeout','recovery','threshold','window','auto_restore','net_enabled','net_interval','net_latency','net_jitter','net_loss')} for cam in snap['show']['cameras']]
        states=[{k:s[k] for k in ('id','health','armed','running','failures','inhibited','colour')} | {'network':{k:v for k,v in s['network_stats'].items() if k in ('samples','latest_ms','mean_ms','min_ms','max_ms','jitter_ms','loss_pct','degraded','history')},'video':{k:v for k,v in s['diagnostics'].items() if k in ('fps','width','height','frame_age','integrity')}} for s in snap['states']]
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('system.json',json.dumps({'version':'0.14.0-dev','platform':platform.system(),'os_release':platform.release(),'architecture':platform.machine(),'python':sys.version.split()[0]},indent=2))
        z.writestr('configuration.json',json.dumps({'cameras':cameras},indent=2,allow_nan=False))
        z.writestr('receiver-status.json',json.dumps(states,indent=2,allow_nan=False))
        rows=io.StringIO(); writer=csv.writer(rows); writer.writerow(['camera_id','sample_age_s','rtt_ms'])
        for s in states:
            for point in s['network'].get('history',[]): writer.writerow([s['id'],point['age'],point['rtt']])
        z.writestr('network-statistics.csv',rows.getvalue())
        z.writestr('README.txt','Sanitised diagnostic snapshot. Raw logs, names, addresses, OSC arguments, credentials and previews are intentionally excluded. Review before sharing.')
    return out.getvalue()

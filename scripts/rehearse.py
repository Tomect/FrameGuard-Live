"""Synthetic eight-camera rehearsal with two loopback dashboards and no live cues."""
import argparse
import http.client
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from contextlib import ExitStack

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from watchdog.controller import Controller
from watchdog.remote import RemoteAccess
from watchdog.server import make_server


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def dashboard(stack, controller, remote=None):
    server = make_server(controller, port=0, remote=remote)
    thread = threading.Thread(target=server.serve_forever, args=(.05,), daemon=True)
    thread.start()
    stack.callback(server.server_close)
    stack.callback(thread.join, 2)
    stack.callback(server.shutdown)
    return server


def status(server):
    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
    try:
        headers = {}
        if server.local_token:
            headers['Authorization'] = 'Bearer ' + server.local_token
        conn.request('GET', '/api/status', headers=headers)
        with conn.getresponse() as response:
            require(response.status == 200, f'Unexpected HTTP status {response.status}')
            return json.load(response)
    finally:
        conn.close()


def rehearse(cycles):
    started = time.monotonic()
    sent, unavailable = [], set()
    cameras = [{'name': f'Camera {i}', 'ip': f'192.0.2.{i}', 'timeout': .5, 'recovery': .5,
                'failure': f'/simulation/{i}/fail', 'restore': f'/simulation/{i}/live',
                'net_interval': 2, 'audible': False} for i in range(1, 9)]
    with ExitStack() as stack:
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        c = Controller(directory, probe=lambda ip: ip not in unavailable, stats_probe=lambda ip: 2.5,
                       sender=lambda host, port, address, args: sent.append(address))
        stack.callback(c.close)
        c.commit({'name': 'Simulation', 'cameras': cameras, 'global_fallback': {
            'enabled': True, 'count': 2, 'failure': '/simulation/all/fail', 'restore': '/simulation/all/live'}})
        local, viewer = dashboard(stack, c), dashboard(stack, c, RemoteAccess())
        report = {'cycles': 0, 'poll_pairs': 0, 'max_pair_ms': 0, 'simulated_sends': 0}
        next_poll = started

        def check():
            nonlocal next_poll
            now = time.monotonic()
            if now < next_poll:
                return
            next_poll = now + .5
            full, public = status(local), status(viewer)
            require(len(full['states']) == len(public['states']) == 8, 'Incomplete dashboard')
            require(not public['operator'] and 'events' not in public and '/simulation/' not in json.dumps(public),
                    'Unexpected viewer data')
            health = full['system_health']
            require(health['workers_alive'] == 8 and not any(w['fault'] for w in health['workers']),
                    'Camera worker fault')
            report['poll_pairs'] += 1
            report['max_pair_ms'] = max(report['max_pair_ms'], round((time.monotonic()-now)*1000, 1))
            report['peak_rss_mb'] = health['resources']['peak_rss_mb']

        def wait_for(predicate, label):
            deadline = time.monotonic() + 5
            while True:
                check()
                with c.lock:
                    if predicate():
                        return
                require(time.monotonic() < deadline, 'Timed out waiting for ' + label)
                time.sleep(.05)

        def healthy():
            return all(s.health == 'healthy' and not s.error for s in c.states.values())

        wait_for(healthy, 'startup')
        require(not any(s.armed for s in c.states.values()) and not sent, 'Unexpected startup action')
        c.command('arm_all')
        for cycle in range(cycles):
            turn = time.monotonic()
            first, second = c.show['cameras'][cycle % 8], c.show['cameras'][(cycle + 1) % 8]
            for camera in (first, second):
                c.command('reset', camera['id'])
            offset = len(sent)
            unavailable.add(first['ip'])
            wait_for(lambda: len(sent) > offset, 'individual fallback')
            require(sent[offset:] == [first['failure']], 'Individual fallback mismatch')
            if cycle % 2:
                unavailable.add(second['ip'])
                wait_for(lambda: c.global_active, 'global fallback')
                unavailable.clear()
                wait_for(healthy, 'global recovery')
                require(c.global_latched and c.global_active, 'Global protection released automatically')
                c.command('global_restore', confirmed=True)
                require(c.global_latched and not c.global_active, 'Latch lost before reset')
                c.command('global_reset', confirmed=True)
                require(sent[offset:] == [first['failure'], '/simulation/all/fail', '/simulation/all/live'],
                        'Unexpected automatic replay')
                for camera in (first, second):
                    c.command('restore', camera['id'])
                require(sent[offset + 3:] == [first['restore'], second['restore']], 'Manual reconciliation mismatch')
            else:
                unavailable.clear()
                wait_for(healthy, 'individual recovery')
                require(sent[offset:] == [first['failure'], first['restore']], 'Automatic restore mismatch')
            # Keep both clients polling between incidents in a longer rehearsal.
            while cycles > 2 and time.monotonic() - turn < 10:
                check()
                time.sleep(.05)
            report.update(cycles=cycle + 1, simulated_sends=len(sent), elapsed_s=round(time.monotonic()-started, 1))
            if (cycle + 1) % 6 == 0:
                print(json.dumps(report), flush=True)
        c.command('disarm_all')
        require(not any(s.armed or s.pending for s in c.states.values()), 'Unexpected final camera state')
        require(not c.global_latched and not c.global_active, 'Unexpected final latch')
        require(len(sent) == cycles * 2 + (cycles // 2) * 3, 'Unexpected output count')
        print('Synthetic rehearsal passed', json.dumps(report), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cycles', type=int, default=2, help='2 for quick check, 6 per minute for longer runs')
    args = parser.parse_args()
    if args.cycles < 2:
        parser.error('Run at least two cycles to include global fallback')
    rehearse(args.cycles)

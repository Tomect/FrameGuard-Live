"""Local rehearsal hints derived from existing observations. Never probe or send."""
def preflight(show, states, health, incoming, alerts, active, latched):
    findings = []

    def flag(title, detail, cid=None):
        findings.append({'title': title, 'detail': detail, 'camera': cid})

    by_id = {state['id']: state for state in states}
    enabled = [camera for camera in show['cameras'] if camera['enabled']]
    if not enabled:
        flag('Monitoring', 'No cameras enabled.')
    for camera in enabled:
        state = by_id[camera['id']]
        reasons = []
        if state['observation_warning']:
            reasons.append(state['observation_warning'])
        elif state['colour'] in ('red', 'purple', 'blue', 'grey'):
            reasons.append(state['status'])
        if not camera['failure']:
            reasons.append('No failure OSC address')
        if camera['auto_restore'] and not camera['restore']:
            reasons.append('Auto restore has no OSC address')
        if state['network_stats'].get('degraded'):
            reasons.append('Network warning')
        if state['network_stats'].get('unavailable'):
            reasons.append('Network diagnostics unavailable')
        if reasons:
            flag(camera['name'], ' · '.join(reasons), camera['id'])

    external = sum(c['mode'] == 'external' for c in enabled)
    if external and not (incoming and incoming['listening']):
        flag('External arming', 'Incoming OSC is not listening. Check externally armed cameras.')
    if alerts['muted']:
        flag('Audio', 'Alerts are muted on the monitoring Mac.')
    elif show['audio']['mode'] == 'off':
        flag('Audio', 'Alerts are off. Confirm that silent monitoring is intended.')
    elif enabled and not any(c['audible'] for c in enabled):
        flag('Audio', 'No enabled camera has audible alerts selected.')
    fallback = show['global_fallback']
    if active:
        flag('Global fallback', 'Active. Individual automatic actions are suppressed.')
    elif latched:
        flag('Global fallback', 'Restored. Manual reset is required before rearming.')
    elif fallback['enabled'] and fallback['mode'] == 'count' and fallback['count'] > len(enabled):
        flag('Global fallback', 'The failure threshold exceeds the number of enabled cameras.')
    for warning in health['warnings']:
        flag('System health', warning)
    return findings

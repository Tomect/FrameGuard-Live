"""Pure camera state machine. All timestamps are monotonic seconds."""
from dataclasses import dataclass, field

@dataclass
class CameraState:
    armed: bool = False
    health: str = 'initialising'
    running: bool = True
    good_since: float | None = None
    bad_since: float | None = None
    bad_reason: str = ''
    last_good: bool | None = None
    failed_at: float | None = None
    recovered_at: float | None = None
    failures: list[float] = field(default_factory=list)
    inhibited: bool = False
    pending: bool = False
    output: str = 'Unknown'
    failure_requested: bool = False
    assess_from: float | None = None
    error: str = ''
    failure_reason: str = ''
    diagnostics: dict = field(default_factory=dict)
    thumbnail: dict | None = None
    network_check: dict = field(default_factory=dict)
    network_stats: dict = field(default_factory=dict)
    network_cancel: object | None = None

    def prune(self, now, cfg):
        self.failures = [t for t in self.failures if now-t <= cfg['window']]

    def _fail(self, now, cfg):
        self.prune(now,cfg)
        self.failures.append(now)
        if len(self.failures) >= cfg['threshold']:
            self.inhibited = True
        self.pending = True
        self.failure_requested = True
        self.output = 'Fallback requested'
        return 'failure'

    def arm(self, now):
        if self.armed: return
        self.armed = True
        self.assess_from = now if self.last_good is not True or self.health == 'failed' else None
        # Previously disarmed faults require a fresh authorisation interval.
        if self.assess_from is not None: self.bad_since = now; self.bad_reason = ''

    def disarm(self, now, cfg):
        if not self.armed: return []
        self.armed = False
        self.assess_from = None
        if self.health == 'failed' and not self.failure_requested:
            self.pending = self.failure_requested = True
            self.output = 'Fallback requested'
            return ['failure']
        return []

    def observe(self, good, now, cfg, onset=None, confirmed=False, reason="Signal unavailable"):
        self.prune(now,cfg)
        if not self.running: return []
        self.error = ''
        actions = []
        self.last_good = good
        if good:
            self.bad_since = None
            self.bad_reason = ''
            self.assess_from = None
            if self.good_since is None: self.good_since = now
            if self.health == 'initialising':
                self.health = 'healthy'
            elif self.health == 'failed' and now-self.good_since >= cfg['recovery']:
                self.health = 'healthy'
                self.failure_reason = ''
                self.recovered_at = now
                self.failure_requested = False
                if self.armed and self.pending and cfg['auto_restore'] and not self.inhibited:
                    self.pending = False
                    self.output = 'Live requested'
                    actions.append('restore')
        else:
            self.good_since = None
            if self.bad_since is None or (self.bad_reason and self.bad_reason != reason):
                self.bad_since = now if onset is None else min(now,onset)
            self.bad_reason = reason
            if confirmed or now-self.bad_since >= cfg['timeout']:
                if self.health != 'failed':
                    self.health = 'failed'
                    self.failed_at = now
                    self.failure_requested = False
                self.failure_reason = reason
                if self.armed and not self.failure_requested and (self.assess_from is None or now-self.assess_from >= cfg['timeout']):
                    actions.append(self._fail(now,cfg))
                    self.assess_from = None
        return actions

    def manual_fail(self):
        self.inhibited = self.pending = self.failure_requested = True
        self.output = 'Fallback requested'
        return ['failure']

    def manual_restore(self, now):
        self.inhibited = self.pending = self.failure_requested = False
        self.output = 'Live requested'
        if self.health == 'failed' or self.last_good is False:
            self.bad_since = self.assess_from = now
            self.bad_reason = ''
        return ['restore']

    def reset_history(self):
        self.failures.clear()

    def flash(self, now):
        return self.running and not self.error and self.health == 'failed' and self.failed_at is not None and 0 <= now-self.failed_at < 30

    def colour(self, now, cfg):
        if not self.running: return 'grey', 'Monitoring stopped'
        if self.error: return 'grey', 'Monitoring error'
        if self.health == 'failed': return 'red', 'Failed'
        if self.health != 'healthy': return 'blue', 'Initialising'
        if self.pending:
            reason = 'Restoration inhibited' if self.inhibited else 'Auto restore disabled' if not cfg['auto_restore'] else 'Manual restoration pending'
            return 'purple', reason
        if self.recovered_at is not None and now-self.recovered_at < cfg['amber']:
            return 'amber', 'Recently recovered'
        return 'green', 'Healthy'

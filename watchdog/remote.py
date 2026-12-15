"""Ephemeral operator sessions for an explicitly enabled trusted-LAN listener."""
import hashlib
import hmac
import secrets
import threading
import time

SESSION_SECONDS = 8 * 3600
MAX_SESSIONS = 64


class RemoteAccess:
    def __init__(self, password=None, previews=False):
        self.previews = previews
        self.enabled = password is not None
        self.salt = secrets.token_bytes(16)
        self.digest = self._hash(password) if self.enabled else None
        self.sessions = {}
        self.lock = threading.Lock()
        self.next_attempt = 0
        self.locked = False
        self.generation = 0

    def _hash(self, password):
        return hashlib.pbkdf2_hmac('sha256', password.encode(), self.salt, 200_000)

    def _prune(self, now):
        self.sessions = {k: v for k, v in self.sessions.items() if v > now}

    def login(self, password, previous=None):
        with self.lock:
            now = time.monotonic()
            if not self.enabled or self.locked or now < self.next_attempt:
                return None
            self.next_attempt = now + 1  # Global rate limit across all addresses.
            generation = self.generation
        # Never hold a lock needed by the controller during password hashing.
        if not isinstance(password, str) or len(password) > 256:
            return None
        try:
            digest = self._hash(password)
        except UnicodeError:
            return None
        if not hmac.compare_digest(digest, self.digest):
            return None
        with self.lock:
            if self.locked or generation != self.generation:
                return None
            now = time.monotonic()
            self._prune(now)
            self.sessions.pop(previous, None)
            if len(self.sessions) >= MAX_SESSIONS:
                return None
            token = secrets.token_urlsafe(32)
            self.sessions[token] = now + SESSION_SECONDS
            return token

    def valid(self, token):
        with self.lock:
            return bool(not self.locked and token and self.sessions.get(token, 0) > time.monotonic())

    def logout(self, token):
        with self.lock:
            self.sessions.pop(token, None)

    def set_locked(self, locked):
        """Revoke sessions and invalidate any sign-ins already in progress."""
        with self.lock:
            if locked != self.locked:
                self.locked = locked
                self.generation += 1
                self.sessions.clear()

    def status(self):
        with self.lock:
            self._prune(time.monotonic())
            return {'locked': self.locked, 'sessions': len(self.sessions)}

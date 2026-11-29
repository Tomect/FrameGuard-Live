"""Ephemeral operator sessions for an explicitly enabled trusted-LAN listener."""
import hashlib, hmac, secrets, threading, time

class RemoteAccess:
    def __init__(self,password=None,previews=False):
        self.previews=previews; self.enabled=password is not None
        self.salt=secrets.token_bytes(16); self.digest=self._hash(password) if self.enabled else None
        self.sessions={}; self.lock=threading.Lock(); self.next_attempt=0
    def _hash(self,password):
        return hashlib.pbkdf2_hmac('sha256',password.encode(),self.salt,200_000)
    def login(self,password):
        with self.lock:
            now=time.monotonic()
            if not self.enabled or now<self.next_attempt: return None
            self.next_attempt=now+1 # global rate limit, including attempts from different addresses
            if not isinstance(password,str) or len(password)>256 or not hmac.compare_digest(self._hash(password),self.digest): return None
            self.sessions={k:v for k,v in self.sessions.items() if v>now}
            if len(self.sessions)>=64: return None
            token=secrets.token_urlsafe(32); self.sessions[token]=now+8*3600; return token
    def valid(self,token):
        with self.lock: return bool(token and self.sessions.get(token,0)>time.monotonic())
    def logout(self,token):
        with self.lock: self.sessions.pop(token,None)

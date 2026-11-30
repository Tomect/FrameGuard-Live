"""Cooperative per-data-directory lock for source and desktop launchers."""
import fcntl
from pathlib import Path

class InstanceLock:
    def __init__(self,directory):
        self.path=Path(directory)/'.instance.lock'
        self.file=None
    def acquire(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        f=self.path.open('a+')
        try: fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            f.close()
            raise RuntimeError('Another FrameGuard instance is using this data directory. Quit it first.')
        except BaseException:
            f.close()
            raise
        self.file=f
        return self
    def close(self):
        if self.file:
            self.file.close()
            self.file=None
    def __enter__(self): return self.acquire()
    def __exit__(self,*args): self.close()

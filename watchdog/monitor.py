import platform, subprocess

def ping(ip):
    # IP validated before use; no shell. Process timeout also bounds OS differences.
    cmd=['ping','-n','-c','1']
    cmd+=['-W','800' if platform.system()=='Darwin' else '1']
    try:
        p=subprocess.run(cmd+[ip],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=1.2)
        if p.returncode not in (0,1) and p.stderr: raise RuntimeError(p.stderr.decode(errors='replace').strip())
        # macOS ping exits 2 on no replies, unlike Linux.
        return p.returncode==0
    except subprocess.TimeoutExpired: return False
    except FileNotFoundError: raise RuntimeError('System ping executable not found')

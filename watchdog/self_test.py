"""Frozen application dashboard smoke test; strictly local, no URL input."""
import http.client
import json

def verify_dashboard(port, token=''):
    """Check only fixed resources on the newly started loopback server."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Invalid local self-test port')
    def get(path, content_type, prefix=None):
        # HTTPConnection connects directly: no URL parsing, proxy discovery,
        # DNS-controlled host, automatic redirects or network-supplied target.
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            conn.request('GET', path, headers={'Authorization':'Bearer '+token})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise RuntimeError(f'Self-test {path}: HTTP {response.status}')
                if response.headers.get_content_type() != content_type:
                    raise RuntimeError(f'Self-test {path}: unexpected content type')
                body = response.read(2_000_001)
                if len(body) > 2_000_000:
                    raise RuntimeError(f'Self-test {path}: response too large')
                if prefix is not None and not body.startswith(prefix):
                    raise RuntimeError(f'Self-test {path}: invalid image signature')
                return body
        finally:
            conn.close()

    if b'FrameGuard Live' not in get('/', 'text/html'):
        raise RuntimeError('Self-test: unexpected dashboard')
    if b'class ShowDesk' not in get('/show.js', 'text/javascript') or b'.showBar' not in get('/show.css', 'text/css'):
        raise RuntimeError('Self-test: missing dashboard resources')
    status = json.loads(get('/api/status', 'application/json'))
    if status['states'] != [] or status['global']['latched']:
        raise RuntimeError('Self-test: unexpected initial state')
    for path in ('/branding/logo.png', '/favicon.png', '/branding/favicon-v2.png', '/apple-touch-icon.png'):
        get(path, 'image/png', b'\x89PNG\r\n\x1a\n')
    get('/branding/favicon-v2.ico', 'image/x-icon', b'\x00\x00\x01\x00\x03\x00')


def verify_runtime(require_ndi=False):
    """Fail explicitly even when Python is invoked with -O."""
    from .alerts import SOUND
    if not SOUND.is_file():
        raise RuntimeError('Self-test: bundled alert sound is missing')
    if require_ndi:
        from . import ndi
        import subprocess
        if not ndi.available():
            raise RuntimeError('Self-test: bundled NDI receiver is unavailable')
        subprocess.run([str(ndi.HELPER), 'self-test'], check=True, timeout=15, capture_output=True, env=ndi.helper_environment())

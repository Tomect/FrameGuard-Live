"""Syntax-check the inline dashboard scripts using Node.js."""
from pathlib import Path
import re, subprocess, tempfile
shared = Path(__file__).resolve().parent.parent/'watchdog'/'show.js'
subprocess.run(['node','--check',str(shared)],check=True)
print('Shared dashboard JavaScript syntax OK')
for page in ('index','remote'):
    html=(Path(__file__).resolve().parent.parent/'watchdog'/f'{page}.html').read_text()
    with tempfile.TemporaryDirectory() as d:
        scripts = re.findall(r'<script\b[^>]*>(.*?)</script>', html, re.S)
        if not any(script.strip() for script in scripts):
            raise RuntimeError(f'No dashboard script found in {page}')
        p = Path(d)/'dashboard.js'
        p.write_text('\n'.join(scripts))
        subprocess.run(['node','--check',str(p)],check=True)
        print(page, 'JavaScript syntax OK')

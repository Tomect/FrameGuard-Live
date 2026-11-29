"""Syntax-check the inline dashboard scripts using Node.js."""
from pathlib import Path
import re, subprocess, tempfile
for page in ('index','remote'):
    html=(Path(__file__).resolve().parent.parent/'watchdog'/f'{page}.html').read_text()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'dashboard.js'; p.write_text('\n'.join(re.findall(r'<script>(.*?)</script>',html,re.S)))
        subprocess.run(['node','--check',str(p)],check=True)
        print(page, 'JavaScript syntax OK')

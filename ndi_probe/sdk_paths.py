"""Validate native SDK paths and pin the source helper's Mach-O dependency."""
from pathlib import Path
import re
import stat
import subprocess
import sys

LIB_NAME = re.compile(r'libndi(?:\.[0-9]+)*\.dylib\Z')

def check_permissions(path, info):
    if info.st_uid != 0 or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise ValueError(f'NDI SDK path must be administrator-owned and not group/world writable: {path}')

def protected_path(value, kind):
    p = Path(value)
    if not p.is_absolute():
        raise ValueError('NDI SDK paths must be absolute')
    p = p.resolve(strict=True)
    for part in (p, *p.parents):
        info = part.stat()
        check_permissions(part, info)
        if part != p and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f'Invalid SDK parent directory: {part}')
    if kind == 'sdk':
        if not p.is_dir():
            raise ValueError('NDI SDK directory required')
    elif kind == 'header':
        if not p.is_file() or p.name != 'Processing.NDI.Lib.h':
            raise ValueError('Expected official NDI SDK header')
    elif kind == 'library':
        if not p.is_file() or not LIB_NAME.fullmatch(p.name):
            raise ValueError('Expected libndi.dylib or versioned NDI dylib')
    else:
        raise ValueError('Unknown SDK path type')
    return p

def dependencies(path, dylib=False):
    output = subprocess.check_output(['/usr/bin/otool', '-arch', 'arm64', '-L', str(path)], text=True)
    lines = output.splitlines()[2 if dylib else 1:]
    return [line.strip().split(' (compatibility version', 1)[0] for line in lines if line.strip()]

def system_dependency(path):
    return path.startswith(('/usr/lib/', '/System/Library/')) and '..' not in Path(path).parts

def pin_library(helper, library):
    library = str(protected_path(library, 'library'))
    deps = dependencies(helper)
    ndi_deps = [dep for dep in deps if LIB_NAME.fullmatch(Path(dep).name)]
    if len(ndi_deps) != 1 or any(not system_dependency(dep) for dep in deps if dep not in ndi_deps):
        raise ValueError('Unexpected native helper dependencies')
    if any(not system_dependency(dep) for dep in dependencies(library, dylib=True)):
        raise ValueError('NDI runtime has unexpected non-system dependencies')
    if ndi_deps[0] != library:
        subprocess.run(['/usr/bin/install_name_tool', '-change', ndi_deps[0], library, str(helper)], check=True)
    deps = dependencies(helper)
    if deps.count(library) != 1 or any(dep != library and not system_dependency(dep) for dep in deps):
        raise ValueError('NDI helper library pinning failed')
    commands = subprocess.check_output(['/usr/bin/otool', '-arch', 'arm64', '-l', str(helper)], text=True)
    if re.search(r'^\s*cmd\s+LC_RPATH\s*$', commands, re.MULTILINE):
        raise ValueError('Unexpected helper runtime search path')

def main():
    try:
        if len(sys.argv) == 3:
            print(protected_path(sys.argv[2], sys.argv[1]))
        elif len(sys.argv) == 4 and sys.argv[1] == 'pin':
            pin_library(sys.argv[2], sys.argv[3])
        else:
            raise ValueError('Usage: sdk_paths.py sdk|header|library PATH or pin HELPER LIBRARY')
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'NDI SDK validation failed: {exc}', file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    raise SystemExit(main())

"""Receipt for the standard, reproducible dashboard pair. No project imports."""

import hashlib
import json
import os
import re
import subprocess

OUTPUTS = ('dashboard.html', 'dashboard.json')
RECEIPT = re.compile(rb'\n<!-- spydell-dashboard/v1 ([a-f0-9]{40}|[a-f0-9]{64}) ([a-f0-9]{64}) -->\n\Z')


def source(folder, roots):
    """Only local, committed inputs qualify. A missing Git client disables expiry."""
    if folder.parent.name != '.spydell' or folder.parent.parent.name != 'docs':
        return None
    root = folder.parents[2]
    if any(path != root for path in roots):
        return None
    sources = [folder / name for name in ('map.md', 'roadmap.md', 'run-log.md')]
    if any(p.is_symlink() for p in sources + [root / 'openspec', root / 'openspec/changes']):
        return None
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}

    def git(*args, data=None):
        return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=root,
                                       input=data, env=env, stderr=subprocess.DEVNULL, timeout=15)

    try:
        # HEAD and the files must be recoverable even if this worktree goes away.
        head = git('rev-parse', '--verify', 'HEAD').strip().decode('ascii')
        ref = git('rev-parse', '--symbolic-full-name', 'HEAD').strip()
        paths = [str(p.relative_to(root)) for p in sources]
        dirty = git('--literal-pathspecs', 'status', '--porcelain=v1', '-z', '--ignored=traditional',
                    '--untracked-files=all', '--', *paths, 'openspec')
        if dirty or not git('--literal-pathspecs', 'ls-files', '-z', '--', *paths[:2]):
            return None
        outputs = [str((folder / name).relative_to(root)) for name in OUTPUTS]
        names = os.fsencode('\0'.join(outputs) + '\0')
        if git('check-ignore', '-z', '--stdin', data=names) != names:
            return None
        return ('' if ref == b'HEAD' else os.fsdecode(ref), head)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def seal(folder, ref, revision, html, data):
    # The receipt is bound to this folder, branch, source revision and BOTH outputs.
    context = json.dumps([str(folder), ref, revision]).encode()
    digest = hashlib.sha256(context + hashlib.sha256(html).digest() + hashlib.sha256(data).digest())
    return f'\n<!-- spydell-dashboard/v1 {revision} {digest.hexdigest()} -->\n'.encode()


def verified_revision(folder, checkout, html, data):
    receipt = RECEIPT.search(html)
    if not receipt or not checkout:
        return None
    revision = receipt[1].decode('ascii')
    ref = checkout.get('ref')
    if not isinstance(ref, str) or (not ref and checkout.get('head') != revision):
        return None
    if receipt[0] == seal(folder, ref, revision, html[:receipt.start()], data):
        return revision
    return None

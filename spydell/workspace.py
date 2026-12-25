"""Git policy for the planning checkout. Never stage files or edit Git metadata."""

from .state import _git, _repository


def checkout(root, *, revision=False):
    if not _repository(root):
        return None
    ref = _git(root, 'symbolic-ref', '--quiet', 'HEAD', allowed=(0, 1)).strip()
    result = dict(root=str(root), ref=ref)
    if revision or not ref:
        result['head'] = _git(root, 'rev-parse', '--verify', '--quiet', 'HEAD', allowed=(0, 1)).strip()
    return result

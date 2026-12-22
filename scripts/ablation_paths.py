"""Resolve ablation write targets before any filesystem mutation."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from shutil import disk_usage

ROOT = Path(__file__).resolve().parents[1]
MIB = 1 << 20


def output_path(path, option):
    root = ROOT.resolve()
    path = Path(path)
    try:
        resolved = (root / path).resolve()
    except (OSError, RuntimeError) as exc:
        raise ValueError(f'Cannot resolve {option}: {path}') from exc
    if not resolved.is_relative_to(root) or resolved == root:
        raise ValueError(f'{option} must resolve inside the project (not its root): {path}')
    return resolved


def require_space(path, minimum):
    parent = Path(path)
    while not parent.exists():
        parent = parent.parent
    free = disk_usage(parent).free
    if free < minimum:
        raise ValueError(f'Insufficient project disk space: need at least {minimum:,} bytes, '
                         f'have {free:,}; free {minimum - free:,} additional bytes')


@contextmanager
def output_log(path):
    if path is None:
        yield
        return
    path = output_path(path, '--log')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream, redirect_stdout(stream), redirect_stderr(stream):
        yield
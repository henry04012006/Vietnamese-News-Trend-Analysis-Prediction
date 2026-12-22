"""Copy only the known Person 3 historical outputs, without editing their manifests."""
import argparse
from pathlib import Path
import shutil
import stat

from ablation_paths import ROOT, output_path, require_space
from run_ablation import save, sha

LAYOUT = {
    'phase7-verified': 'evaluations/phase7-verified',
    'causes-xlsx': 'analyses/causes-xlsx',
    'input-audit.json': 'logs/input-audit.json',
    'tests.log': 'logs/tests.log',
    'detector': '.',  # Flatten only the former runs-root, not the run directories.
}
RUN_NAMES = {'smoke', 'person3-smoke', 'person3-smoke-next'}


def assert_plain(path):
    if getattr(path.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or path.is_symlink():
        raise ValueError(f'Relocation refuses source links: {path}')


def source_files(source):
    assert_plain(source)
    if source.is_file():
        yield source
    elif source.is_dir():
        for child in sorted(source.iterdir()):
            yield from source_files(child)
    else:
        raise ValueError(f'Not a regular file or directory: {source}')


def relocate(source, base, manifest):
    base = output_path(base, 'relocation destination')
    manifest = output_path(manifest, 'relocation manifest')
    if manifest.exists():
        raise FileExistsError(manifest)
    if source.exists():
        assert_plain(source)
    inventory, planned = [], []
    for name, dest in LAYOUT.items():
        origin, target = source / name, base / dest
        row = {'historical_source': str(origin), 'project_destination': target.relative_to(ROOT).as_posix(),
               'status': 'missing', 'files': []}
        inventory.append(row)
        if not origin.exists():
            continue
        if name == 'detector':
            assert_plain(origin)
            roots = [origin / n for n in sorted(RUN_NAMES) if (origin / n / 'manifest.json').is_file()]
        else:
            roots = [origin]
        row['status'] = 'present' if roots else 'no recognized runs'
        for root in roots:
            for old in source_files(root):
                new = output_path(target / old.relative_to(origin) if old != origin else target, 'relocated file')
                if new == manifest or old.resolve() == new:
                    raise ValueError(f'Relocation source/destination collision: {new}')
                planned.append((row, old, new))
    if len({new for _, _, new in planned}) != len(planned):
        raise ValueError('Duplicate relocation destinations')
    verified, required = [], 16384
    for row, old, new in planned:
        digest = sha(old)
        if new.exists() and (not new.is_file() or sha(new) != digest):
            raise ValueError(f'Refusing to overwrite a different artifact: {new}')
        copied = not new.exists()
        if copied:
            required += old.stat().st_size + 8192
        required += 1024  # Manifest and filesystem allocation allowance.
        verified.append((row, old, new, digest, copied))
    require_space(base, required)
    for row, old, new, digest, copied in verified:
        if copied:
            new.parent.mkdir(parents=True, exist_ok=True)
            with old.open('rb') as src, new.open('xb') as dst:
                shutil.copyfileobj(src, dst)
        if sha(new) != digest or sha(old) != digest:
            raise ValueError(f'SHA-256 mismatch while copying {old}')
        row['files'].append({'source': str(old), 'destination': new.relative_to(ROOT).as_posix(),
                             'source_sha256': digest, 'destination_sha256': digest,
                             'status': 'copied' if copied else 'already-identical'})
    manifest.parent.mkdir(parents=True, exist_ok=True)
    save(manifest, {'schema_version': 1, 'entries': inventory})
    print(f'{len(verified)} files SHA-256 verified; inventory: {manifest.relative_to(ROOT)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--historical-source', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    try:
        relocate(args.historical_source.absolute(), ROOT / 'results/ablation', args.manifest)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Relocation refused: {exc}\n')


if __name__ == '__main__':
    main()
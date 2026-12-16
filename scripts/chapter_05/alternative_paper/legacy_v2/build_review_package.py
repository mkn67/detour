#!/usr/bin/env python3
"""Package review artifacts without raw trip records or existing project changes."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'
SCRIPT_DIR = ROOT / 'scripts/chapter_05/alternative_paper'
PAPER_DIR = ROOT / 'chapters/05_conclusion_future_work/alternative_paper'


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    manifest = json.loads((SCRIPT_DIR/'experiment_manifest.json').read_text())
    selections = {BASE / x['path'] for x in manifest['artifacts']}
    directories = {x.parent for x in selections}
    directories.update(BASE/x for x in ['final_sprint_audit_20261129_01','oracle_replay_audit_20261129_01',
        'final_sprint_figures_20261129_04','june_forecast_replay_sprint_20261129_01',
        'may_description_20261129_01','may_spatial_20261129_01','june_figures_20261129_02',
        'stage_a_review_20261129_01'])
    for directory in directories:
        if not directory.is_dir():
            raise FileNotFoundError(directory)
        selections.update(path for path in directory.iterdir() if path.is_file())
    selections.update(path for path in SCRIPT_DIR.iterdir() if path.is_file() and path.suffix in {'.py','.md','.json','.txt'})
    for subdir in ('audits', 'legacy_v2'):
        sub = SCRIPT_DIR / subdir
        if sub.is_dir():
            selections.update(path for path in sub.iterdir() if path.is_file() and path.suffix in {'.py','.md','.json','.txt'})
    for doc_dir in (PAPER_DIR, PAPER_DIR / 'v2'):
        if doc_dir.is_dir():
            selections.update(path for path in doc_dir.iterdir() if path.is_file() and path.suffix in {'.md','.txt','.csv'})
    selections.add(ROOT/'chapters/05_conclusion_future_work/manuscript/chapter5_conclusion.md')
    selections.add(ROOT/'data/raw/taxi+_zone_lookup.csv')
    selections.update(path for path in (ROOT/'data/zones/shp').iterdir() if path.is_file())
    missing = [str(path) for path in selections if not path.is_file()]
    if missing:
        raise FileNotFoundError(str(missing))
    checksums = ''.join(f'{sha256(path)}  {path.relative_to(ROOT)}\n' for path in sorted(selections))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(selections):
            archive.write(path,path.relative_to(ROOT))
        archive.writestr('SHA256SUMS',checksums)
        archive.writestr('PACKAGE_README.txt', 'Review package. Start at chapters/05_conclusion_future_work/alternative_paper/README.md (V2 history in v2/REPRODUCIBILITY.md)\nRaw TLC and full Silver trip records are excluded. See that file for requirements and limitations.\n')
    with zipfile.ZipFile(args.output) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError(f'Corrupt member: {corrupt}')
    print('Package:', args.output, 'files:',len(selections),'SHA256:',sha256(args.output))


if __name__ == '__main__':
    main()

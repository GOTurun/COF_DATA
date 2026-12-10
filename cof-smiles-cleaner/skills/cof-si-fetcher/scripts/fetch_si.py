"""Unified Supporting-Information fetcher for the COF audit.

Open channels only (no login): Elsevier CDN, Europe PMC, Nature/Springer ESM,
MDPI. DOIs behind Cloudflare are reported with browser-ready URLs instead of
being fetched.

    python fetch_si.py --doi 10.1016/j.aca.2024.342502
    python fetch_si.py --queue 数据文件/_si_queue_20261027.json --only-missing
    python fetch_si.py --queue ... --blocked-out 数据文件/_si_browser_queue.json
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sources

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
DEFAULT_QUEUE = os.path.join(ROOT, '数据文件', '_si_queue_20261027.json')
DEFAULT_OUT = os.path.join(ROOT, '工作_si_main', 'pdf')
DEFAULT_MANIFEST = os.path.join(ROOT, '数据文件', '_si_download_manifest.json')


def stem_of(doi):
    return doi.replace('/', '_')


def existing_si(outdir, stem):
    if not os.path.isdir(outdir):
        return []
    hits = [n for n in os.listdir(outdir)
            if n.lower().startswith(stem.lower() + '_si') and os.path.getsize(os.path.join(outdir, n)) >= sources.MIN_BYTES]
    return sorted(hits)


def queue_entries(path):
    """(doi, already_has_si) for every queue file, whatever shape it has.

    The pipeline writes three shapes: a list of `{"doi": ...}` entries
    (`_si_queue_*.json`, where the `has_si2` flag says the SI is already held), a
    bare list of DOI strings (`_browser_queue_nodoi_*.json`) and a dict with an
    `entries` list plus publisher metadata (`_si_browser_queue_*.json`). All three
    mean "these are the papers somebody still owes us", and having to reshape a
    queue before feeding it to the fetcher is how a batch gets quietly skipped.
    """
    with open(path, encoding='utf-8') as f:
        q = json.load(f)
    if isinstance(q, dict):
        q = q.get('entries') or q.get('dois') or []
    for entry in q:
        if isinstance(entry, str):
            yield entry, False
        elif isinstance(entry, dict) and entry.get('doi'):
            yield entry['doi'], bool(entry.get('has_si2') or entry.get('has_si'))


def load_dois(args):
    dois = list(args.doi or [])
    for path in (args.queue or []):
        for doi, has_si in queue_entries(path):
            if args.only_missing and has_si:
                continue
            dois.append(doi)
    seen, out = set(), []
    for d in dois:
        d = d.strip()
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doi', action='append', help='one DOI, repeatable')
    ap.add_argument('--queue', action='append', default=[],
                    help='queue json; repeatable, and any of the three shapes the '
                         'pipeline writes (entries list, DOI list, {"entries": ...})')
    ap.add_argument('--only-missing', action='store_true',
                    help='with --queue, skip entries already flagged has_si2 / has_si')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--manifest', default=DEFAULT_MANIFEST)
    ap.add_argument('--source', help='restrict to els|epmc|springer|mdpi (comma separated)')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='re-download even if a file exists')
    ap.add_argument('--blocked-out', help='write browser queue for Cloudflare-only DOIs')
    args = ap.parse_args()

    dois = load_dois(args)
    if not dois:
        ap.error('nothing to do: pass --doi or --queue')
    only = set(args.source.split(',')) if args.source else None
    os.makedirs(args.out, exist_ok=True)
    manifest = sources.load_manifest(args.manifest)

    done = failed = skipped = 0
    blocked = []
    by_source = collections.Counter()

    for doi in dois:
        stem = stem_of(doi)
        if args.dry_run:
            print(f'  plan {doi} -> {sources.routes_for(doi)}')
            continue
        if not args.force and existing_si(args.out, stem):
            skipped += 1
            continue
        saved, used = [], None
        for name in sources.routes_for(doi):
            if only and name not in only:
                continue
            fetcher = sources.FETCHERS[name]
            try:
                saved = fetcher(doi, args.out, stem, lambda m, d=doi: print(f'    {d}: {m}'))
            except Exception as exc:
                print(f'    {doi}: {name} raised {type(exc).__name__}: {exc}')
                saved = []
            if saved:
                used = name
                break
        if saved:
            manifest[doi] = {'source': used, 'files': saved}
            by_source[used] += 1
            done += 1
            print(f'  ok   {doi} [{used}] ' + ', '.join(f['file'] for f in saved))
        else:
            manifest.setdefault(doi, {'source': None, 'files': [], 'error': 'no open copy'})
            if doi.split('/')[0] in sources.BLOCKED_PREFIXES:
                blocked.append(doi)
            failed += 1
            print(f'  miss {doi}')
        sources.dump_manifest(args.manifest, manifest)

    print(f'\nfetched={done} skipped={skipped} failed={failed} blocked={len(blocked)}')
    if by_source:
        print('by source:', dict(by_source))

    if args.blocked_out:
        rows = []
        for doi in blocked:
            publisher, urls = sources.blocked_route(doi)
            rows.append({'doi': doi, 'publisher': publisher, 'urls': urls})
        with open(args.blocked_out, 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        print(f'wrote {len(rows)} blocked DOIs to {args.blocked_out}')
        print('by publisher:', dict(collections.Counter(r['publisher'] for r in rows)))


if __name__ == '__main__':
    main()

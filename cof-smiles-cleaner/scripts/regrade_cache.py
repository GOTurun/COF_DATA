# -*- coding: utf-8 -*-
"""regrade_cache.py - post-run pass: re-apply the CURRENT grading rules
(boundary matching + COF-context guard) to every cached entry, using the
stored title/abstract of each 'best'. Entries whose best no longer passes
are demoted to unmatched so the next resolve_dois.py run re-fetches them.

Run after resolve_dois.py finishes (it uses the same cache file)."""
import json
import sys

sys.path.insert(0, '.')
sys.stdout.reconfigure(encoding='utf-8')
import resolve_dois as R

c = json.load(open('doi_cache.json', encoding='utf-8'))
# human-verified entries are never re-graded/demoted
try:
    _manual = {r['cof_name'] for r in json.load(
        open('reviewed_doi_overrides.json', encoding='utf-8'))
        .get('reviews', []) if r.get('status') == 'verified'}
except Exception:
    _manual = set()
demoted = []
for name, v in c.items():
    b = v.get('best')
    if not b:
        continue
    if name in _manual or b.get('source') == 'manual' or b.get('verified'):
        continue
    g = R.grade(name, b.get('title') or '', b.get('abstract') or '')
    if g != b['match']:
        print('DEMOTE %-24s %s -> %s  (%s)'
              % (name[:24], b['match'], g, b['doi']))
        v['best'] = None
        demoted.append(name)
if demoted:
    json.dump(c, open('doi_cache.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
print('checked all, demoted %d entries' % len(demoted))

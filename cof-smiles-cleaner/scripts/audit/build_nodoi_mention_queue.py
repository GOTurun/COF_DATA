# -*- coding: utf-8 -*-
"""Turn the mention-only rows of the reverse scan into a paper-hunting queue.

A mention is not evidence. `scan_nodoi_corpus.py` reports 475 rows whose name
appears in a cached document only as someone else's material, a comparison or a
figure caption - none of that lets a DOI be written, and this script writes
nothing either. What a mention is good for is pointing: the paper that mentions
`X` almost always cites the paper that made `X`, and the citation sits in the
same paragraph, often with its DOI printed next to it.

So each queued row carries

  * the document that mentions it, with the sentence,
  * the DOIs printed within a couple of sentences of that mention - the trail to
    the original synthesis, which is the thing actually worth fetching,
  * what we already hold for each of those DOIs (body cache / SI cache / PDF),
    which decides whether the next step is a download or an audit.

Output is a JSON queue, a Markdown table for a person, and a flat DOI list for
the downloaders (`cof-si-fetcher`, the browser queue). Nothing here touches the
database; the write path stays gate 1 + gate 2 + gate 3.

Usage:
  python 工作_si_main/build_nodoi_mention_queue.py \
      --scan 数据文件/_nodoi_corpus_scan_<date>_mentions.json \
      --queue 数据文件/_nodoi_mention_queue_<date>.json \
      --table 数据文件/_nodoi_mention_review_<date>.md \
      --dois 数据文件/_nodoi_fetch_list_<date>.txt
"""
import argparse
import collections
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '工作_si_main'))
import textindex as T                                    # noqa: E402
import cut_si_jobs as CUT                                # noqa: E402
import verify_job_doi_identity as G                      # noqa: E402
from audit_body_candidates import clean                   # noqa: E402

DB = os.path.join(ROOT, '数据文件', 'cof_data_smiles_dois.json')
DOI_RE = re.compile(r'10\.\d{4,9}/[^\s"\'<>()\[\],;]+')
WINDOW = 900

PUBLISHER = {'10.1002': 'Wiley', '10.1007': 'Springer', '10.1016': 'Elsevier',
             '10.1021': 'ACS', '10.1039': 'RSC', '10.1038': 'Nature',
             '10.1088': 'IOP', '10.1126': 'Science', '10.1155': 'Wiley-Hindawi',
             '10.1186': 'BMC', '10.3390': 'MDPI', '10.1021/ac': 'ACS',
             '10.21203': 'Research Square', '10.26434': 'ChemRxiv',
             '10.48550': 'arXiv', '10.5194': 'Copernicus', '10.7122': 'others'}


def doi_of_stem(stem):
    return stem.replace('_', '/', 1)


def publisher(doi):
    for pref in sorted(PUBLISHER, key=len, reverse=True):
        if doi.startswith(pref):
            return PUBLISHER[pref]
    return 'other'


# Wiley prints every Angewandte-paper DOI twice, once as the international edition
# and once as the German one, and Crossref happily returns both - a fetch list that
# carries both downloads the same PDF twice. These are the code pairs seen in this
# corpus; the numeric suffix is identical, so collapse on it.
WILEY_ALIAS = {'ange': 'anie', 'chmd': 'cmdp', 'advm': 'adma', 'anlu': 'anie',
               'cine': 'anie', 'inte': 'anie'}


FOLDED = set()


def canonical_doi(doi):
    # ACS registers its Supporting Information as a DOI of its own
    # (`10.1021/acsaem.3c02484.s001`). A download list that names the SI object sends a
    # person to a page with no article on it, so the object is folded onto the paper it
    # belongs to and the fold is counted, not done silently.
    m = re.match(r'^(.+)\.s00\d$', doi)
    if m:
        FOLDED.add(doi)
        doi = m.group(1)
    m = re.match(r'^10\.1002/([a-z]{4})\.', doi)
    if m and m.group(1) in WILEY_ALIAS:
        return doi.replace('/' + m.group(1) + '.', '/' + WILEY_ALIAS[m.group(1)] + '.', 1)
    return doi


def plausible_doi(doi):
    """Reject truncated regex captures: `10.1002/anie.202` and `10.1021/acs.nanolett.5`
    are not DOIs, they are a DOI cut where the extractor stopped. Every real COF
    publisher suffix carries a run of four digits or more (anie.202402095,
    jacs.9b00543, D2TA00328G), so that is the test - and a queue of 30 lines that a
    person has to work through is worth one cheap shape check."""
    suffix = doi.split('/', 1)[1] if '/' in doi else ''
    return bool(suffix) and bool(re.search(r'\d{4,}', suffix.replace('-', '')))


def holding(doi):
    """What is on disk for one DOI - the answer to the only question that decides
    whether a lead costs a download or just a read.

    Every document type counts, not only the PDF and the text cache: the corpus
    keeps SI as `.docx` (RSC/ACS supplementary), and a reader that asks only about
    PDFs calls a 13 MB SI that is on the shelf a missing one. The extension is
    part of the token so the next step reads correctly - `si-cache` means the text
    exists, `si-pdf`/`si-docx` without it means extract before auditing, and a DOI
    with nothing at all is the only one that costs a download.
    """
    stem = doi.replace('/', '_', 1)
    have = []
    for kind, tag in ((T.MAIN, 'body'), (T.SI, 'si')):
        if T.texts(stem, kind):
            have.append(tag + '-cache')
        if T.pdfs(stem, kind):
            have.append(tag + '-pdf')
        for ext in sorted({os.path.splitext(d)[1].lstrip('.').lower()
                           for d in T.documents(stem, kind)
                           if not d.lower().endswith('.pdf')}):
            have.append('%s-%s' % (tag, ext))
    return have


def nearby_dois(stem, kind, at, cache):
    """DOIs printed around the mention: the citation trail out of a mentioning
    paper and into the paper that made the material.

    The scan's `at` offset is counted in the SAME cleaned-and-squashed text that
    `best_text()` produced, so re-reading the cache has to run `clean()` before
    `squash()` too - skipping it slides every window and quietly finds no trail.
    """
    text = doc_text(stem, kind, cache)
    lo = max(0, int(at) - WINDOW)
    hi = min(len(text), int(at) + WINDOW)
    out = []
    for m in DOI_RE.finditer(text[lo:hi]):
        d = m.group(0).rstrip('.,;:.-')
        if d not in out and d != doi_of_stem(stem):
            out.append(d)
    return out


REF_MARK = re.compile(r'[\[(](\d{1,3})[\])]')


def doc_text(stem, kind, cache):
    """The same cleaned-and-squashed text the scan measured its offsets in."""
    key = (stem, kind)
    if key not in cache:
        p = T.texts(stem, kind)
        cache[key] = (CUT.squash(clean(open(p[0], encoding='utf-8',
                                            errors='ignore').read()))
                      if p else '')
    return cache[key]


def ref_entries(text, ref_start, cache):
    """number -> reference entry, read out of this document's own reference list.

    A mention almost never carries the cited paper's DOI; it carries `[12]`. The
    DOI, when there is one, is printed in the reference entry - which is why the
    trail has to be resolved through the list rather than searched near the
    sentence. Only the section gate 2 already knows how to find is parsed, so a
    bracket number in the body is never mistaken for a reference definition.
    """
    key = (id(text), ref_start)
    if key in cache:
        return cache[key]
    tail = text[ref_start:]
    marks = [(m.start(), int(m.group(1))) for m in REF_MARK.finditer(tail)]
    out = {}
    for j, (pos, num) in enumerate(marks):
        end = marks[j + 1][0] if j + 1 < len(marks) else len(tail)
        chunk = tail[pos:end].strip()
        if 1 <= num <= 300 and (num not in out or len(chunk) > len(out[num])):
            out[num] = chunk
    cache[key] = out
    return out


def citation_trail(stem, kind, sentence, cache, ref_cache):
    """Where a mention points: the numbered references it carries, and what those
    reference entries name (DOI when printed, otherwise the entry itself)."""
    text = doc_text(stem, kind, cache)
    ref_start = G.ref_section_start(text)
    if ref_start is None:
        return []
    entries = ref_entries(text, ref_start, ref_cache)
    tail = sentence[-70:]
    nums = [int(m.group(1)) for m in REF_MARK.finditer(tail)]
    trail = []
    for n in nums[-4:]:
        e = entries.get(n)
        if not e:
            continue
        dois = [d.rstrip('.,;:.-') for d in DOI_RE.findall(e)]
        trail.append({'ref': n, 'dois': dois[:3], 'entry': e[:200]})
    return trail


def ref_year(entry):
    m = re.search(r'\b(19[5-9]\d|20[0-3]\d)\b', entry)
    return m.group(1) if m else ''


def surname(entry):
    """First author surname out of a reference entry: `J.-R. Wang, K. Song, ...`."""
    first = re.split(r'[,;]', entry[:120])[0]
    toks = [t for t in re.split(r'[\s\.]+', first) if t]
    return toks[-1].lower() if toks else ''


def ref_volume(entry):
    m = re.search(r',\s*v?\s?(\d{1,3})\s*(?:,|\.)', entry[-60:])
    return m.group(1) if m else ''


def accept_hit(hit, year, vol, sn):
    """One Crossref hit is a lead only if every mark the reference entry printed is
    PRESENT in the hit and equal to it. An absent field is not agreement: a hit with no
    volume is a preprint or an SI object, and a hit with no author list cannot name the
    first author at all. Kept as its own function so the negative cases are testable
    without a network."""
    if not hit.get('doi') or not hit.get('title'):
        return False
    if year and str(hit.get('year') or '') != year:
        return False
    if vol and (hit.get('volume') or '').strip() != vol:
        return False
    fams = [re.sub(r'[^a-z]', '', a.lower()) for a in (hit.get('authors') or [])]
    # a reference entry always starts with the first author, so the hit's FIRST author
    # has to be that surname; matching anywhere in the list let a self-driving-car paper
    # in the same volume through because a "Wang" sits third on its author line
    if sn and (not fams or fams[0] != sn):
        return False
    return True


def crossref_trail(ref, stats):
    """Resolve a reference entry that prints no DOI through Crossref's bibliographic
    search. Year, volume AND the first author's surname must all be present in the hit
    and agree with the entry: the entry gives no title, and volume+year alone has been
    matched by an unrelated paper in the same issue. The hit is only a lead to fetch, but
    a wrong lead sends a person to the wrong paper."""
    import crossref as X
    hits, source = X.search_bib(ref['entry'])
    stats[source] = stats.get(source, 0) + 1
    year, vol, sn = ref_year(ref['entry']), ref_volume(ref['entry']), surname(ref['entry'])
    out = [h for h in hits if accept_hit(h, year, vol, sn)][:2]
    time.sleep(0.35)
    return out, source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan', required=True)
    ap.add_argument('--queue', required=True)
    ap.add_argument('--table', required=True)
    ap.add_argument('--dois', default='')
    ap.add_argument('--crossref', action='store_true',
                    help='resolve reference entries that print no DOI through a '
                         'Crossref bibliographic query (network; answers are cached '
                         'in 数据文件/_crossref_bibsearch.json and committed, so a '
                         'later run is offline and reproducible)')
    args = ap.parse_args()

    scan = json.load(open(args.scan, encoding='utf-8'))
    rows = json.load(open(DB, encoding='utf-8'))
    db_dois = {r.get('paper_doi') for r in rows if r.get('paper_doi')}
    cache = {}
    ref_cache = {}
    stats = {}
    queue = []
    for d in scan.get('detail', []):
        if d.get('status') != 'mention-only' or not d.get('mentioned_in'):
            continue
        mentions = []
        for m in d['mentioned_in']:
            doi = doi_of_stem(m['stem'])
            kind = {'main': T.MAIN, 'si': T.SI}[m['kind']]
            trail = nearby_dois(m['stem'], kind, m.get('at', 0), cache)
            refs = citation_trail(m['stem'], kind, m['quote'], cache, ref_cache)
            if args.crossref:
                for r in refs:
                    if not r['dois']:
                        r['crossref'], _ = crossref_trail(r, stats)
            mentions.append({'doi': doi, 'publisher': publisher(doi),
                             'kind': m['kind'], 'occurrences': m['occ'],
                             'holding': holding(doi), 'sentence': m['quote'],
                             'cited_nearby': trail[:6], 'cited_refs': refs,
                             'doi_already_written': doi in db_dois})
        # the most-cited document first: a name mentioned five times in one paper is
        # a better place to start than one mentioned once in five papers
        mentions.sort(key=lambda m: (-m['occurrences'], -len(m['cited_nearby']),
                                     -len(m['cited_refs'])))
        pointed = {canonical_doi(t) for m in mentions for t in m['cited_nearby']
                   if plausible_doi(canonical_doi(t))}
        pointed |= {canonical_doi(d2) for m in mentions for r in m['cited_refs']
                    for d2 in r['dois'] if plausible_doi(canonical_doi(d2))}
        pointed |= {canonical_doi(h['doi']) for m in mentions for r in m['cited_refs']
                    for h in r.get('crossref', [])
                    if plausible_doi(canonical_doi(h['doi']))}
        queue.append({'idx': d['idx'], 'cof_name': d['cof_name'],
                      'occurrences': sum(m['occurrences'] for m in mentions),
                      'mentioning_documents': len(mentions),
                      'trail_dois': sorted(pointed),
                      'trail_via_crossref': sorted({canonical_doi(h['doi'])
                                                    for m in mentions
                                                    for r in m['cited_refs']
                                                    for h in r.get('crossref', [])
                                                    if plausible_doi(h['doi'])}),
                      'ref_entries': sorted({'%d %s' % (r['ref'], r['entry'][:120])
                                             for m in mentions for r in m['cited_refs']})[:6],
                      'mentions': mentions})

    by_doi = collections.Counter()
    trail_rows = collections.Counter()
    for q in queue:
        for m in q['mentions']:
            by_doi[m['doi']] += 1
        for t in q['trail_dois']:
            # a trail DOI is counted by how many rows point at it, never by how many
            # rows mention it - the two columns mean different things downstream
            trail_rows[t] += 1
    all_t = set(by_doi) | set(trail_rows)

    def line(doi):
        return {'doi': doi, 'rows_mentioning_it': by_doi.get(doi, 0),
                'rows_pointed_at_by_a_citation': trail_rows.get(doi, 0),
                'publisher': publisher(doi), 'holding': holding(doi),
                'already_written_in_db': doi in db_dois}
    fetch = [line(d) for d in sorted(all_t,
             key=lambda d: (-(by_doi.get(d, 0) + trail_rows.get(d, 0)), d))]
    need = [f for f in fetch if not f['holding']]
    have_ = [f for f in fetch if f['holding']]

    rows_with_refs = len([q for q in queue if q['ref_entries']])
    with open(args.queue, 'w', encoding='utf-8') as f:
        json.dump({'at': scan.get('at'), 'rule': 'a mention never writes; it only '
                   'names a paper to read and, through the citation next to it, the '
                   'paper to fetch',
                   'rows': len(queue), 'mention_dois': len(by_doi),
                   'trail_dois': len(trail_rows),
                   'rows_with_a_resolved_citation': rows_with_refs,
                   'crossref_queries': stats,
                   'rows_with_a_crossref_trail': len([q for q in queue
                                                      if q['trail_via_crossref']]),
                   'dois_to_fetch': len(need), 'dois_already_on_disk': len(have_),
                   'rows_without_any_mention': scan['rows_mentioned_only'] - len(queue),
                   'queue': queue, 'fetch_list': fetch},
                  f, indent=1, ensure_ascii=False)

    md = ['# 仅被提及的行：提及它们的论文，和它们引用到的原文（%s）' % scan.get('at'), '',
          '这一张表**不写库**。提及不等于合成——本行材料在那篇论文里是别人的原料、对比对象或图注，'
          '所以它不能给任何行一个 DOI。它的用处是指路：提到 `X` 的论文通常**引用了做出 `X` 的那篇**，'
          '而引用号（`[12]`）就贴在提及句子的句尾，DOI（如果印了）在**参考文献表那一条里**，'
          '不在句子附近。所以每行给三样：①提及它的文档与句子；②句尾引用号在本篇参考文献表里解析出的条目'
          '（含条目内印着的 DOI）；③我们手里已有什么（正文/SI 缓存、PDF）。', '',
          f'- 排队行数：{len(queue)}（另有 {scan["rows_mentioned_only"] - len(queue)} 行只在无 DOI 归属的缓存里被提到）',
          f'- 提及这些行的文档：{len(by_doi)} 个 DOI（这些论文**本来就在我们手里**）',
          f'- 句尾引用号被解析成参考条目的行：**{rows_with_refs}**',
          f'- 条目里印着 DOI 的行：{len([q for q in queue if any(r["dois"] for m in q["mentions"] for r in m["cited_refs"])])}',
          f'- 靠 Crossref 书目检索补出 DOI 的行：{len([q for q in queue if q["trail_via_crossref"]])}'
          + ('（未启用 Crossref）' if not args.crossref else ''),
          f'- 由此得到的被引用 DOI：{len(trail_rows)} 个',
          f'- 需要下载的：{len(need)} 个；已经在盘上、只等读的：{len(have_)} 个', '',
          '| 行号 | COF 名 | 提及次数 | 提及它的 DOI | 引用条目里解析出的 DOI | 手里有什么 |',
          '|---|---|---|---|---|---|']
    for q in sorted(queue, key=lambda x: (-x['occurrences'], x['idx']))[:250]:
        m = q['mentions'][0]
        md.append('| %d | %s | %d | %s（%d 篇） | %s | %s |' % (
            q['idx'], (q['cof_name'] or '')[:34], q['occurrences'], m['doi'],
            q['mentioning_documents'], ', '.join(q['trail_dois'][:3]) or '-',
            '+'.join(m['holding']) or '无'))
    md += ['', '## 下载清单（按被提及/被引用次数排序）', '',
           '| DOI | 出版商 | 提及它行数 | 引用指向它行数 | 手里有什么 | 库里已用过 |',
           '|---|---|---|---|---|---|']
    for f_ in fetch[:200]:
        md.append('| %s | %s | %d | %d | %s | %s |' % (
            f_['doi'], f_['publisher'], f_['rows_mentioning_it'],
            f_['rows_pointed_at_by_a_citation'], '+'.join(f_['holding']) or '无',
            '是' if f_['already_written_in_db'] else ''))
    if len(fetch) > 200:
        # A cap that is not said out loud is how a lead disappears: the rest of them are
        # in the queue file, and the reader has to be told to go there.
        md.append('')
        md.append(f'**本表只列前 200 个**；其余 {len(fetch) - 200} 个 DOI 在 '
                  f'`{os.path.relpath(args.queue, ROOT)}` 的 `fetch_list` 里，'
                  f'未列入的一律是只被 1 行指向的低优先线索。')
    open(args.table, 'w', encoding='utf-8').write('\n'.join(md) + '\n')

    if args.dois:
        with open(args.dois, 'w', encoding='utf-8') as f:
            for f_ in need:
                f.write(f_['doi'] + '\t' + f_['publisher'] + '\t'
                        + str(f_['rows_mentioning_it'] + f_['rows_pointed_at_by_a_citation'])
                        + '\n')

    print(f'rows queued: {len(queue)} | mentioning DOIs: {len(by_doi)} | '
          f'rows with a resolved citation: {rows_with_refs} | '
          f'rows with a Crossref trail: {len([q for q in queue if q["trail_via_crossref"]])} | '
          f'trail DOIs: {len(trail_rows)} | to fetch: {len(need)} | on disk: {len(have_)}')
    if FOLDED:
        print(f'SI-object DOIs folded onto their paper: {len(FOLDED)} '
              + ', '.join(sorted(FOLDED)))
    if stats:
        print('crossref queries:', json.dumps(stats, ensure_ascii=False))
    print('wrote', args.queue)
    print('wrote', args.table)
    if args.dois:
        print('wrote', args.dois)


if __name__ == '__main__':
    main()

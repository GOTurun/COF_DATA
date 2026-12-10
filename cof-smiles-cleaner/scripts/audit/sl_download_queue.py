"""Turn a shortlist download list into the queue the standing fetchers read.

`nodoi_shortlist.py --download` writes the residue of the reading: candidate
papers that no rank could be scored against because the corpus holds no text for
them. As a plain TSV that file is a finding with no consumer - `nodoi_hunt.py
--fetch` reaches it only inside a full hunt run, and a hunt re-scores 1500 rows
to fetch two Elsevier SI. This is the missing adapter: one list in, one
`SI_QUEUE` JSON out, in the shape `fetch_elsevier.py` and
`fetch_springer_nature.py` already read, and with the corpus asked first.

Asking the corpus first is not politeness. A download list is a snapshot of one
past run's ignorance: `10.1002/adma.202303018` was on the 2026-10-31 list while
`textindex` had answered its SI since 10-29. Lines the index already holds go to
an `already-on-disk` count instead of a fetch, because "we downloaded it twice"
is the failure mode `check_zip_dupes.py` and `corpus_cleanup.py` exist to undo.

Open channels only. The rest of the list is printed as the browser queue a
person clicks - no shadow libraries, and no headless solve of a publisher
challenge.

Usage:
    python 工作_si_main/sl_download_queue.py --list 数据文件/_nodoi_download_20261031.txt \
        --out 数据文件/_si_queue_slfetch_20261031.json [--show 20]
"""
import json
import os
import sys
import cli_help  # noqa: E402  (--help answers, never jobs)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textindex as T        # noqa: E402
import cofnames as C         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the prefixes the standing open-channel fetchers can serve without a session
OPEN = {'10.1016': 'fetch_elsevier.py', '10.1038': 'fetch_springer_nature.py',
        '10.1007': 'fetch_springer_nature.py'}


def main():
    cli_help.answer_if_help(__doc__)
    a = sys.argv
    lst = a[a.index('--list') + 1] if '--list' in a else ''
    out = a[a.index('--out') + 1] if '--out' in a else ''
    show = int(a[a.index('--show') + 1]) if '--show' in a else 20
    if not lst or not out:
        sys.exit('needs --list <download.tsv> --out <si_queue.json>')

    T.build(force=True)
    queue, on_disk, manual = [], [], []
    for line in open(lst, encoding='utf-8'):
        if not line.strip():
            continue
        parts = line.rstrip('\n').split('\t')
        doi, rows = parts[0].strip(), (parts[1] if len(parts) > 1 else '')
        stem = C.doi_stem(doi)
        has_body, has_si = bool(T.texts(stem, T.MAIN)), bool(T.texts(stem, T.SI))
        entry = {'doi': doi, 'prefix': doi.split('/', 1)[0],
                 'rows': [int(rows)] if rows.isdigit() else [],
                 'n_rows': int(rows) if rows.isdigit() else 0,
                 'body': '', 'has_body': has_body, 'has_si': has_si,
                 'need_si': not has_si, 'from': os.path.basename(lst)}
        if has_body and has_si:
            on_disk.append(entry)
        elif entry['prefix'] in OPEN:
            queue.append(entry)
        else:
            manual.append(entry)

    json.dump(queue, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('list %s: %d DOI lines' % (os.path.basename(lst), len(queue)
                                     + len(on_disk) + len(manual)))
    print('  queued for an open-channel fetcher: %d -> %s' % (len(queue), out))
    by = {}
    for e in queue:
        by.setdefault(OPEN[e['prefix']], []).append(e['doi'])
    for script in sorted(by):
        print('    %s: %d  %s' % (script, len(by[script]), ', '.join(by[script])))
    print('  already on disk (nothing to download): %d' % len(on_disk))
    for e in on_disk:
        print('    %s  body=%s si=%s' % (e['doi'], e['has_body'], e['has_si']))
    print('  needs a person (paywalled / no open channel): %d' % len(manual))
    for e in sorted(manual, key=lambda x: -x['n_rows'])[:show]:
        print('    %-34s %2s row(s)  body=%s si=%s'
              % (e['doi'], e['n_rows'], e['has_body'], e['has_si']))
    print('verdict_queue_written: %s' % ('yes' if queue else 'nothing to fetch'))


if __name__ == '__main__':
    main()

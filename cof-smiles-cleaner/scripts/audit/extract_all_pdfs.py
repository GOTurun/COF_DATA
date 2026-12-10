"""Extract PyMuPDF body text for every paper PDF we hold, not just the queue.

The audit matcher reads the article cache (`<doi>__main__mu.txt` in
工作_si_main/text_body), so a row is only re-verifiable once its paper has a
text file there. extract_body_text.py walks the SI queue; this walks the PDF
corpus instead, so the cache covers every article on disk (including DOIs whose
queue entry was already resolved).

    python 工作_si_main/extract_all_pdfs.py            # dry: report what is missing
    python 工作_si_main/extract_all_pdfs.py --write    # extract the missing ones

SRC_DIRS / OUT are env-overridable (SRC_DIRS=a:b).
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cofnames as C  # noqa: E402
from extract_body_text import extract  # noqa: E402  same clean()/block-order logic
import cli_help  # noqa: E402  (--help answers, never jobs)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIRS = [d for d in os.environ.get(
    'SRC_DIRS', '_repo/cof-smiles-cleaner/papers:工作_si_main/pdf').split(':')
    if os.path.isdir(os.path.join(ROOT, d))]
OUT = os.path.join(ROOT, '工作_si_main', 'text_body')
MIN_BYTES = int(os.environ.get('MIN_BYTES', 2000))
DOIs = os.environ.get('DOI_LIST')  # optional json list of dois


def pdf_stems():
    """Every article PDF on disk, one entry per DOI stem.

    Which PDF is the article and which is the SI is read off the `__main` /
    `__SI` token - it used to be guessed from the file name's tail, which is
    exactly how a supporting-info PDF nearly ended up in the body cache.
    """
    seen = {}
    for d in SRC_DIRS:
        for p in sorted(glob.glob(os.path.join(ROOT, d, '*.pdf'))):
            f = os.path.basename(p)
            if C.parse_name(f)['kind'] != C.MAIN:
                continue
            seen.setdefault(C.parse_name(f)['doi'], p)
    return seen


def main():
    cli_help.answer_if_help(__doc__)
    write = '--write' in sys.argv
    os.makedirs(OUT, exist_ok=True)
    pdfs = pdf_stems()
    want = None
    if DOIs:
        want = {C.doi_stem(d) for d in json.load(open(DOIs, encoding='utf-8'))}
    cached = {}
    for f in os.listdir(OUT):
        p = C.parse_name(f)
        if p['kind'] == C.MAIN and p['ext'] == '.txt':
            cached[p['doi']] = os.path.join(OUT, f)
    todo = sorted(s for s in pdfs if (want is None or s in want)
                  and not (cached.get(s) and os.path.getsize(cached[s]) > MIN_BYTES))
    print(f'pdfs={len(pdfs)} cached={len(cached)} to_extract={len(todo)} write={write}')
    if not write:
        for s in todo[:40]:
            print('  ', s)
        print('(dry run — nothing written)')
        return
    done = small = err = 0
    for s in todo:
        dst = os.path.join(OUT, C.build(s, C.MAIN, tool='mu', ext='.txt'))
        try:
            n = extract(pdfs[s], dst)
            if n < MIN_BYTES:
                small += 1
                print(f'  small {s} {n}', flush=True)
            else:
                done += 1
        except Exception as exc:
            err += 1
            os.path.exists(dst) and os.remove(dst)
            print(f'  ERR {s} {type(exc).__name__}: {exc}', flush=True)
    print(f'extracted={done} too_small={small} errors={err}')


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Supporting Information for publishers that answer a plain HTTP request.

Springer/Nature serve their ESM files from media.springernature.com without a
bot wall, unlike ACS/Wiley/RSC, so those come down here instead of through the
browser. Anything answering 401/403 is reported so the browser route takes over.

Run:  python si_curl.py 10.1038/am.2017.209
      python si_curl.py 10.1007/s40843-026-4165-1=10.1007_s40843-025-3950-x
"""
import os
import re
import subprocess
import sys

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
SKIP = re.compile(r"\.(mp4|mov|avi|wmv|gif|png|jpe?g|tiff?|bmp|zip)$", re.I)
NL = chr(10)


def get(url, secs=180):
    r = subprocess.run(["curl", "-sS", "-L", "--max-time", str(secs), "-A", UA,
                        "-w", NL + "%{http_code}", url], capture_output=True)
    body, _, code = r.stdout.rpartition(NL.encode())
    try:
        return int(code.strip()), body
    except ValueError:
        return 0, body


def main():
    work = os.path.dirname(os.path.abspath(__file__))
    for spec in [a for a in sys.argv[1:] if not a.startswith("--")]:
        doi, _, want_safe = spec.partition("=")
        st, raw = get("https://link.springer.com/article/" + doi)
        text = raw.decode("utf-8", "replace")
        print("== %s page %d %d bytes" % (doi, st, len(raw)))
        if st != 200:
            continue
        urls = sorted({m.group(0).replace("&amp;", "&") for m in
                       re.finditer(r'https://media\.springernature\.com/[^"\'<> ]+', text)})
        urls = [u for u in urls if "MOESM" in u and not SKIP.search(u.split("?")[0])]
        print("   %d ESM files" % len(urls))
        m = re.match(r"(10\.[^/]+)/(.+)", doi)
        safe = want_safe or (m.group(1) + "_" + m.group(2))
        target = os.path.join(work, "si", safe)
        os.makedirs(target, exist_ok=True)
        n = 0
        for u in urls:
            name = u.split("/")[-1]
            st2, blob = get(u, 300)
            if st2 != 200 or len(blob) < 1000:
                print("   miss %s -> %d" % (name, st2))
                continue
            open(os.path.join(target, name), "wb").write(blob)
            print("   ok %s %.1f MB" % (name, len(blob) / 1e6))
            n += 1
        if n:
            subprocess.call([sys.executable, os.path.join(work, "harvest_si.py"),
                             "--safe", safe, "--reprocess"])
        else:
            print("   nothing filed - needs the browser route")


if __name__ == "__main__":
    main()

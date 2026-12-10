# -*- coding: utf-8 -*-
"""Probe whether Supporting Information is reachable from this machine.

Only official publisher hosts are contacted - no shadow libraries. Prints the HTTP
status of each candidate URL plus any supplementary-file link found on the article
page, so we know which publishers can be scripted and which need a real browser
session with institutional access.

Run:  python si_probe.py
"""
import re
import subprocess
import sys

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def get(url, head=False):
    cmd = ["curl", "-s", "-k", "-L", "--max-time", "35", "-A", UA,
           "-w", "\n@@%{http_code} %{size_download} %{content_type}"]
    if head:
        cmd += ["-I"]
    cmd.append(url)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    body = r.stdout or ""
    tail = body.rsplit("@@", 1)
    return (tail[1].strip() if len(tail) > 1 else "?"), body.replace(tail[-1] if tail else "", "")


CANDIDATES = [
    ("RSC  d1cc06461d", ["https://www.rsc.org/suppdata/d1/cc/d1cc06461d/d1cc06461d.pdf",
                         "https://doi.org/10.1039/D1CC06461D"]),
    ("Nature s41598-024-58761-w", ["https://www.nature.com/articles/s41598-024-58761-w",
                                   "https://www.nature.com/articles/s41598-024-58761-w/supplementary-information"]),
    ("Springer s40843-026-4165-1", ["https://link.springer.com/article/10.1007/s40843-026-4165-1"]),
    ("Wiley adma.202406256", ["https://onlinelibrary.wiley.com/doi/10.1002/adma.202406256"]),
    ("ACS jacs.0c04594", ["https://pubs.acs.org/doi/10.1021/jacs.0c04594"]),
    ("MDPI nano15080582", ["https://www.mdpi.com/2079-4991/15/8/582",
                           "https://www.mdpi.com/2079-4991/15/8/582/supplementary"]),
    ("Elsevier cej.2024.155018", ["https://doi.org/10.1016/j.cej.2024.155018"]),
    ("ChemRxiv prechem.3c00118", ["https://doi.org/10.1021/prechem.3c00118"]),
]

SI_PAT = re.compile(r'href="([^"]*(?:suppl|Suppl|MOESM|suppdata|mediaObject|mmc\d)[^"]*)"', re.I)

for label, urls in CANDIDATES:
    for u in urls:
        st, body = get(u)
        links = sorted(set(SI_PAT.findall(body)))[:6]
        print("%-28s %-6s %s" % (label, st.split()[0] if st != "?" else "?", u[:78]))
        for l in links:
            print("        SI ->", l[:150])
        if not links and len(body) > 500:
            print("        (page fetched, %d bytes, no SI href matched)" % len(body))

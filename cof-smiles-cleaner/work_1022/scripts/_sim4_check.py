# -*- coding: utf-8 -*-
"""Self-check for traces_SIM group 4: json load, status counts, quote coverage."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_traces import squash, quote_coverage  # noqa

WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WORK, "traces_SIM")
sys.stdout.reconfigure(encoding="utf-8")

SAFES = ["10.1021_jacs.9b03463", "10.1021_acssuschemeng.8b05373",
         "10.1021_jacs.9b07644", "10.1021_jacs.9b10007",
         "10.1021_jacs.9b13824"]

req_top = ["doi", "safe", "paper_title_zh", "review_paper", "materials", "missed_zh"]
req_mat = ["material_name_in_paper", "status", "evidence_section", "evidence_quote",
           "monomers", "conditions", "new_records", "share_recipe_with", "si_only",
           "confidence", "notes_zh"]
ok = True
for safe in SAFES:
    p = os.path.join(OUT, safe, "extract.json")
    d = json.load(open(p, encoding="utf-8"))
    b = json.load(open(os.path.join(WORK, "briefs", safe + ".json"), encoding="utf-8"))
    hay = squash(b["paper_excerpt"])
    miss = [k for k in req_top if k not in d]
    syn = [m for m in d["materials"] if m["status"] == "SYNTHESIZED"]
    print("%-30s materials=%2d SYNTHESIZED=%2d new_records=%d  missing_keys=%s"
          % (safe, len(d["materials"]), len(syn),
             sum(len(m["new_records"]) for m in d["materials"]), miss or "-"))
    if miss:
        ok = False
    for m in d["materials"]:
        mk = [k for k in req_mat if k not in m]
        q = m["evidence_quote"]
        cov = quote_coverage(q, hay)
        head40 = re.sub(r"\s+", " ", q)[:40]
        head_ok = re.sub(r"\s+", " ", b["paper_excerpt"]).find(head40) >= 0
        flag = ""
        if cov < 0.8 or not head_ok or mk or not (150 <= len(q) <= 620):
            flag = "  <== CHECK"
            ok = False
        print("   %-42s %-11s cov=%.2f head40=%s len=%3d keys=%s%s"
              % (m["material_name_in_paper"][:42], m["status"], cov,
                 "Y" if head_ok else "N", len(q), mk or "-", flag))
        for nr in m["new_records"]:
            if len(nr.get("ligands") or []) < 2:
                print("      NEW_RECORD ligands<2:", nr.get("cof_name"))
                ok = False
            for k in ("cof_name", "ligands", "conditions", "why"):
                if k not in nr:
                    print("      NEW_RECORD missing", k)
                    ok = False
print("ALL OK" if ok else "PROBLEMS FOUND")

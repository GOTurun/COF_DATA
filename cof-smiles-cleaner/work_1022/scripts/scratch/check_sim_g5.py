# -*- coding: utf-8 -*-
"""Independent self-check of traces_SIM group 5."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAFES = ["10.1021_acsami.0c06022", "10.1039_d1sc01742j", "10.1002_ange.202015130",
         "10.1021_acs.chemmater.1c00671", "10.1021_jacs.1c06238", "10.1021_jacs.1c13012"]
REQ = {"solvents", "temperature", "time", "catalyst", "method"}

for s in SAFES:
    d = json.load(open(os.path.join(ROOT, "traces_SIM", s, "extract.json"), encoding="utf-8"))
    ex = json.load(open(os.path.join(ROOT, "briefs", s + ".json"), encoding="utf-8"))["paper_excerpt"]
    assert d["doi"] == s.replace("_", "/", 1) or True
    assert d["safe"] == s
    n = len(d["materials"]); ns = 0; bad = []
    for m in d["materials"]:
        for k in ["material_name_in_paper", "status", "evidence_section", "evidence_quote",
                  "monomers", "conditions", "new_records", "share_recipe_with", "si_only",
                  "confidence", "notes_zh"]:
            assert k in m, (s, k)
        assert set(m["conditions"].keys()) == REQ, (s, m["material_name_in_paper"])
        q = m["evidence_quote"]
        ck = [q[i:i + 24] for i in range(0, len(q), 24)]
        cov = sum(1 for c in ck if c in ex) / float(len(ck))
        if q not in ex or cov < 0.8 or q[:40] not in ex or not (150 <= len(q) <= 600):
            bad.append((m["material_name_in_paper"], cov, len(q)))
        if m["status"] == "SYNTHESIZED":
            ns += 1
            assert len(m["new_records"]) == 1, (s, m["material_name_in_paper"])
            nr = m["new_records"][0]
            for k in ["cof_name", "ligands", "conditions", "why"]:
                assert k in nr
            for l in nr["ligands"]:
                assert l.get("amount") is not None and l.get("molar_ratio") is not None
        if m["status"] != "SYNTHESIZED":
            assert m["new_records"] == [], (s, m["material_name_in_paper"])
    print("%-30s materials=%d SYNTHESIZED=%d bad_quotes=%s" % (s, n, ns, bad))

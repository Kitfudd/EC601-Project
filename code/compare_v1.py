#!/usr/bin/env python3
"""Compare the v2 run with the poster v1 record (transcribed in sprint-3/results/).

    python code/compare_v1.py --run-dir sprint-4/results --v1 sprint-3/results

v1 was scored against one speaker (ZH1), so v2 is recomputed against ZH1 alone for a like-for-like comparison.
Reads v2's analysis outputs only (summary.json, tables/model_probabilities.csv). Writes
<run>/analysis/changes_vs_v1.json and prints a summary. Post-hoc comparison; not part of the analysis plan.
"""
import argparse
import csv
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--v1", required=True, type=Path)
    a = ap.parse_args()
    an = a.run_dir / "analysis"
    s = json.loads((an / "summary.json").read_text(encoding="utf-8"))
    cands, ref = s["candidates"], s["reference"]
    P = {}
    for r in csv.DictReader(open(an / "tables" / "model_probabilities.csv", encoding="utf-8")):
        P[(r["condition"], r["item_id"], r["candidate"])] = {k: float(v) for k, v in r.items() if k.startswith("P_")}
    nouns = [k[2:] for k in next(iter(P.values())) if k not in ("P_avg", "P_avg_length_normalised")]

    def pick(cond, iid, key="P_avg"):
        vals = {c: P[(cond, iid, c)][key] for c in cands}
        best = max(vals.values())
        return next(c for c in cands if vals[c] == best)

    v1 = {r["item_id"]: r for r in csv.DictReader(open(a.v1 / "v1_record.csv", encoding="utf-8"))}
    v1n = {r["measure"]: (int(r["k"]), int(r["n"])) for r in csv.DictReader(open(a.v1 / "v1_record_counts.csv", encoding="utf-8"))}
    objs = [i for i in s["objects"] if i in v1]
    zh1 = {i: ref[i]["by_speaker"]["ZH1"] for i in objs}
    out = {"note": "v1 = record transcribed from the poster v1 results sheets; v2 recomputed against ZH1 alone. Post-hoc comparison.",
           "choices": [], "counts": [], "image_effect_zh1": []}
    for cond in ("photo", "description", "grey", "noun_only"):
        for i in objs:
            now = pick(cond, i)
            out["choices"].append({"item_id": i, "object": v1[i]["object"], "condition": cond,
                                   "v1": v1[i][cond], "v2": now, "changed": now != v1[i][cond]})
        k2 = sum(pick(cond, i) == zh1[i] for i in objs)
        out["counts"].append({"measure": f"{cond}_vs_zh1", "v1": v1n[f"{cond}_vs_zh1"], "v2": [k2, len(objs)]})
    for nn in nouns:
        k2 = sum(pick("photo", i, f"P_{nn}") == zh1[i] for i in objs)
        out["counts"].append({"measure": f"photo_{nn}_only_vs_zh1", "v1": v1n[f"photo_{nn}_only_vs_zh1"], "v2": [k2, len(objs)]})
    for i in objs:
        y = zh1[i]
        e2 = P[("photo", i, y)]["P_avg"] - P[("grey", i, y)]["P_avg"]
        out["image_effect_zh1"].append({"item_id": i, "object": v1[i]["object"], "classifier": y,
                                        "v1_rounded": float(v1[i]["E_grey_zh1"]), "v2": round(e2, 4),
                                        "difference": round(e2 - float(v1[i]["E_grey_zh1"]), 4)})
    (an / "changes_vs_v1.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    changed = [c for c in out["choices"] if c["changed"]]
    print("choices changed:", [f"{c['object']} {c['condition']}: {c['v1']} -> {c['v2']}" for c in changed] or "none")
    for c in out["counts"]:
        print(f"  {c['measure']:<28} v1 {c['v1'][0]}/{c['v1'][1]}  v2 {c['v2'][0]}/{c['v2'][1]}")
    print("  largest image-effect difference:", max(abs(e["difference"]) for e in out["image_effect_zh1"]))


if __name__ == "__main__":
    main()

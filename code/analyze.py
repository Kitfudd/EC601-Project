#!/usr/bin/env python3
"""The script runs a frozen analysis for the classifier pilot. It implements the analysis plan outlined in the docs/PROCEDURE.md document.
The numbers that appear in the poster, video, etc. come from the summary.json written by this script.

    python code/analyze.py --run-dir results/<run> --speakers data/speakers_public.csv \
        --items data/items_A.csv --checks data/speaker_checks_public.csv \
        [--compare-run results/<earlier run>]

Inputs: scores.csv, choices.csv, perception.csv and run_log.json from pilot_classifiers.py.
Model probabilities are recomputed from the raw log-probabilities in scores.csv (and checked
against choices.csv). Writes <run>/analysis/: summary.json, report.md, tables/*.csv.
Standard library only, runs on CPU.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

# Same z value as pilot_classifiers.py
Z = 1.96
CONDITIONS = ["photo", "grey", "noun_only", "description"]
DEFAULT = {
    "zh-TW": {"個"},
    "ja": {"個", "つ"},
}


# ================================================================== 
# Helpers
# ==================================================================
def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def write_csv(path, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wilson(k, n):
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def prop(k, n, ci=True):
    out = {"k": k, "n": n, "rate": round(k / n, 4) if n else None}
    if ci and n:
        lo, hi = wilson(k, n)
        out["ci95_wilson"] = [round(lo, 4), round(hi, 4)]
    return out


def fmt(p):
    if not p["n"]:
        return "n/a"
    s = f"{p['k']}/{p['n']}"
    return s + (f" [{p['ci95_wilson'][0]:.2f}, {p['ci95_wilson'][1]:.2f}]" if "ci95_wilson" in p else "")


def softmax(d):
    m = max(d.values())
    e = {k: math.exp(v - m) for k, v in d.items()}
    z = sum(e.values())
    return {k: v / z for k, v in e.items()}


def argmax(P, order):
    """First candidate with the highest probability, in candidate order (as pilot_classifiers.py)."""
    return max(order, key=lambda c: P[c])


def pattern(counts):
    xs = sorted(counts.values(), reverse=True)
    return "–".join(map(str, xs + ([0] if len(xs) == 1 else [])))


# ================================================================== 
# main
# ==================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--speakers", required=True, type=Path, help="data/speakers_public.csv")
    ap.add_argument("--items", required=True, type=Path, help="data/items_A.csv")
    ap.add_argument("--checks", type=Path, help="data/speaker_checks_public.csv (wording checks)")
    ap.add_argument("--lang", default="zh-TW")
    ap.add_argument("--compare-run", type=Path, help="earlier run folder (e.g. poster v1) for the change log")
    a = ap.parse_args()
    lang, run = a.lang, a.run_dir
    out = run / "analysis"

    # Inputs
    items = [r for r in load_csv(a.items) if r["lang"] == lang and r["test"] == "A"]
    iids = [r["item_id"] for r in items]
    meta = {r["item_id"]: r for r in items}
    nouns = {r["item_id"]: [n for n in r["noun"].split("|") if n] for r in items}
    spk = [r for r in load_csv(a.speakers) if r["lang"] == lang and r["item_id"] in meta]
    for r in spk:
        r["acc"] = [x for x in r["acceptable"].split("|") if x]
    speakers = sorted({r["speaker_id"] for r in spk})
    scores = [r for r in load_csv(run / "scores.csv") if r["lang"] == lang and r["item_id"] in meta]
    choices = {
        (r["item_id"], r["condition"]): r
        for r in load_csv(run / "choices.csv")
        if r["lang"] == lang and r["item_id"] in meta
    }
    perc = (
        {r["item_id"]: r for r in load_csv(run / "perception.csv") if r["lang"] == lang}
        if (run / "perception.csv").exists()
        else {}
    )
    log = json.loads((run / "run_log.json").read_text(encoding="utf-8"))
    order = log.get("candidates", {}).get(lang) or list(dict.fromkeys(r["candidate"] for r in scores))
    conds = [c for c in CONDITIONS if any(r["condition"] == c for r in scores)]

    # Speaker reference (recomputed to check against the run's speaker_reference.csv)
    ref = {}
    for iid in iids:
        rs = [r for r in spk if r["item_id"] == iid]
        counts = Counter(r["preferred"] for r in rs)
        top, k = counts.most_common(1)[0] if rs else (None, 0)
        maj = top if rs and 2 * k > len(rs) else None
        acc = set(counts)
        for r in rs:
            acc.update(r["acc"])
        ref[iid] = {
            "n": len(rs),
            "counts": dict(counts),
            "pattern": pattern(counts) if rs else "",
            "majority": maj,
            "acceptable": sorted(acc),
            "by_speaker": {r["speaker_id"]: r["preferred"] for r in rs},
        }
    with_maj = [i for i in iids if ref[i]["majority"]]
    checks = []
    run_ref = run / "speaker_reference.csv"
    if run_ref.exists():
        for r in load_csv(run_ref):
            if r["lang"] == lang and r["item_id"] in ref:
                theirs = None if r["majority"] == "variable/none" else r["majority"]
                if theirs != ref[r["item_id"]]["majority"]:
                    checks.append(f"majority differs from run's speaker_reference.csv for {r['item_id']}")

    # Model probabilities from raw log-probabilities
    # Each key maps to candidate scores and token counts
    S = defaultdict(dict)
    for r in scores:
        S[(r["condition"], r["item_id"], r["noun"])][r["candidate"]] = (
            float(r["logprob"]),
            int(r["n_tokens"]),
        )
    Pn, Pln, P, Pl, ch, chl, chn = {}, {}, {}, {}, {}, {}, {}
    for cond in conds:
        for iid in iids:
            acc_p, acc_l = defaultdict(float), defaultdict(float)
            for nn in nouns[iid]:
                s = S[(cond, iid, nn)]
                pn = softmax({c: s[c][0] for c in order})
                pl = softmax({c: s[c][0] / s[c][1] for c in order})
                Pn[(cond, iid, nn)], Pln[(cond, iid, nn)] = pn, pl
                chn[(cond, iid, nn)] = argmax(pn, order)
                for c in order:
                    acc_p[c] += pn[c] / len(nouns[iid])
                    acc_l[c] += pl[c] / len(nouns[iid])
            P[(cond, iid)], Pl[(cond, iid)] = dict(acc_p), dict(acc_l)
            ch[(cond, iid)], chl[(cond, iid)] = argmax(acc_p, order), argmax(acc_l, order)
            row = choices.get((iid, cond))
            if row and row["choice"] != ch[(cond, iid)]:
                checks.append(
                    f"choice for {iid}/{cond} differs from choices.csv "
                    f"({row['choice']} vs {ch[(cond, iid)]})"
                )

    def gen(cond, iid):
        r = choices.get((iid, cond))
        return r["generated"] if r else ""

    # Primary/secondary measures
    measures = {}
    for cond in conds:
        m = {
            "forced_choice_vs_majority": prop(
                sum(ch[(cond, i)] == ref[i]["majority"] for i in with_maj),
                len(with_maj),
            ),
            "forced_choice_in_acceptable_set_all_objects": prop(
                sum(ch[(cond, i)] in ref[i]["acceptable"] for i in iids),
                len(iids),
            ),
            "generation_vs_majority": prop(
                sum(gen(cond, i) == ref[i]["majority"] for i in with_maj),
                len(with_maj),
            ),
            "generation_parseable": prop(
                sum(gen(cond, i) not in ("", "UNPARSED") for i in iids),
                len(iids),
                ci=False,
            ),
            "default_classifier_choices": prop(
                sum(ch[(cond, i)] in DEFAULT.get(lang, set()) for i in iids),
                len(iids),
                ci=False,
            ),
        }
        measures[cond] = m
    primary = measures["photo"]["forced_choice_vs_majority"] if "photo" in measures else None

    per_noun = {}
    if "photo" in conds:
        for nn in nouns[iids[0]]:
            per_noun[nn] = prop(
                sum(chn[("photo", i, nn)] == ref[i]["majority"] for i in with_maj),
                len(with_maj),
            )

    length_norm = {}
    if "photo" in conds:
        changed = [i for i in iids if chl[("photo", i)] != ch[("photo", i)]]
        length_norm = {
            "objects_whose_photo_choice_changes": changed,
            "forced_choice_vs_majority": prop(
                sum(chl[("photo", i)] == ref[i]["majority"] for i in with_maj),
                len(with_maj),
            ),
        }

    prior = {}
    for cond in [c for c in ("grey", "noun_only") if c in conds]:
        prior[cond] = {}
        for nn in nouns[iids[0]]:
            base = Pn[(cond, iids[0], nn)]
            dev = max(abs(Pn[(cond, i, nn)][c] - base[c]) for i in iids for c in order)
            top = sorted(order, key=lambda c: -base[c])[:3]
            prior[cond][nn] = {
                "top3": [[c, round(base[c], 4)] for c in top],
                "max_abs_difference_across_objects": round(dev, 6),
            }
            # Identical inputs; allow for GPU floating-point noise
            if dev > 1e-4:
                checks.append(
                    f"{cond} prior for noun {nn} differs across objects "
                    f"(max {dev:.2e}): inputs should be identical"
                )

    effects = {}
    for i in iids:
        y = ref[i]["majority"]
        e = {}
        for other in [c for c in ("grey", "noun_only") if c in conds]:
            if "photo" not in conds:
                continue
            if y:
                e[f"E_{other}"] = round(P[("photo", i)][y] - P[(other, i)][y], 4)
            else:
                # Calculate an effect for each classifier a speaker preferred (no majority)
                e[f"E_{other}_by_answer"] = {
                    c: round(P[("photo", i)][c] - P[(other, i)][c], 4)
                    for c in sorted(ref[i]["counts"])
                    if c in P[("photo", i)]
                }
        effects[i] = e

    pairs = []
    if "photo" in conds:
        for r in spk:
            i, nn = r["item_id"], r["noun"]
            seen = chn[("photo", i, nn)] if nn in nouns[i] else None
            pairs.append({
                "speaker_id": r["speaker_id"],
                "code": r["code"],
                "item_id": i,
                "list": r["list"],
                "noun_seen": nn,
                "speaker_preferred": r["preferred"],
                "speaker_also_acceptable": "|".join(r["acc"]),
                "model_choice_seen_noun": seen,
                "model_choice_avg": ch[("photo", i)],
                "match_seen_noun": seen == r["preferred"],
                "match_avg": ch[("photo", i)] == r["preferred"],
                "seen_noun_choice_in_speaker_set": seen in ({r["preferred"]} | set(r["acc"])),
            })
    pair_summary = (
        {
            k: prop(sum(p[k] for p in pairs), len(pairs), ci=False)
            for k in ("match_seen_noun", "match_avg", "seen_noun_choice_in_speaker_set")
        }
        if pairs
        else {}
    )

    # Descriptive
    rig = {
        i: dict(Counter(r["rigidity"] for r in spk if r["item_id"] == i))
        for i in iids
    }
    rig_by_speaker = {
        s: dict(Counter(r["rigidity"] for r in spk if r["speaker_id"] == s))
        for s in speakers
    }
    conf = {
        s: [
            int(r["confidence"])
            for r in spk
            if r["speaker_id"] == s and r["confidence"].isdigit()
        ]
        for s in speakers
    }
    shape_ok = prop(
        sum(r["shape"] == meta[r["item_id"]]["shape_class"] for r in spk),
        len(spk),
        ci=False,
    )
    model_perc = {}
    if perc:
        model_perc = {
            "shape_correct": prop(
                sum(perc[i]["shape"] == perc[i]["intended_shape"] for i in iids if i in perc),
                len(perc),
                ci=False,
            ),
            "count_is_3": prop(
                sum(perc[i]["count"] == "3" for i in iids if i in perc),
                len(perc),
                ci=False,
            ),
            "rigidity_as_designed": prop(
                sum(perc[i]["rigidity"] == perc[i]["intended_rigidity"] for i in iids if i in perc),
                len(perc),
                ci=False,
            ),
            "by_object": {
                i: {
                    "shape": perc[i]["shape"],
                    "rigidity": perc[i]["rigidity"],
                    "count": perc[i]["count"],
                }
                for i in iids
                if i in perc
            },
        }
    wording = []
    if a.checks and a.checks.exists():
        for r in load_csv(a.checks):
            if r["lang"] == lang and (r["natural"] != "Y" or r["contains_classifier"] == "Y" or r["better_wording"]):
                wording.append(
                    {
                        k: r[k]
                        for k in ("speaker_id", "check", "natural", "contains_classifier", "better_wording")
                    }
                )

    # Exploratory
    xtab = Counter((r["rigidity"], r["preferred"]) for r in spk)
    xtab_long = Counter(
        (r["rigidity"], r["preferred"])
        for r in spk
        if meta[r["item_id"]]["shape_class"] == "long"
    )
    model_rig_vs_choice = {
        i: {"perceived_rigidity": perc[i]["rigidity"], "photo_choice": ch[("photo", i)]}
        for i in iids
        if i in perc and "photo" in conds
    }

    # Change log against an earlier run
    changes = None
    if a.compare_run:
        old = {
            (r["item_id"], r["condition"]): r
            for r in load_csv(a.compare_run / "choices.csv")
            if r["lang"] == lang
        }
        old_log = json.loads((a.compare_run / "run_log.json").read_text(encoding="utf-8"))
        old_ref = (
            {
                r["item_id"]: None if r["majority"] == "variable/none" else r["majority"]
                for r in load_csv(a.compare_run / "speaker_reference.csv")
                if r["lang"] == lang
            }
            if (a.compare_run / "speaker_reference.csv").exists()
            else {}
        )
        rows = []
        for i in iids:
            for cond in conds:
                o = old.get((i, cond), {})
                rows.append({
                    "item_id": i,
                    "code": meta[i]["code"],
                    "condition": cond,
                    "choice_before": o.get("choice", ""),
                    "choice_now": ch[(cond, i)],
                    "choice_changed": bool(o) and o.get("choice") != ch[(cond, i)],
                    "reference_before": old_ref.get(i) or "",
                    "reference_now": ref[i]["majority"] or "",
                })
        oc, nc = old_log.get("candidates", {}).get(lang, []), order
        changes = {
            "compare_run": str(a.compare_run),
            "candidates_added": [c for c in nc if c not in oc],
            "candidates_removed": [c for c in oc if c not in nc],
            "model_before": {
                k: old_log.get(k)
                for k in (
                    "model",
                    "revision_requested",
                    "revision_loaded",
                    "transformers",
                    "torch",
                    "gpu",
                    "date",
                )
            },
            "choice_changes": [r for r in rows if r["choice_changed"]],
            "rows": rows,
        }

    # Outputs
    summary = {
        "plan": "docs/PROCEDURE.md#analysis-plan (frozen before the v2 run)",
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "language": lang,
        "speakers": speakers,
        "objects": iids,
        "provenance": {
            "run_dir": str(run),
            "analysis_code_sha256": sha256(__file__),
            "speakers_file_sha256": sha256(a.speakers),
            "items_file_sha256": sha256(a.items),
            **{
                k: log.get(k)
                for k in (
                    "model",
                    "revision_requested",
                    "revision_loaded",
                    "revision_resolved_on_hub",
                    "code_version",
                    "transformers",
                    "torch",
                    "accelerate",
                    "gpu",
                    "dtype",
                    "quantization",
                    "date",
                )
            },
            "run_input_sha256": log.get("sha256"),
        },
        "candidates": order,
        "reference": ref,
        "objects_with_majority": with_maj,
        "primary": {
            "definition": "photo condition, forced choice (averaged over both nouns) equals the speaker "
                          "majority; objects with a strict majority; Wilson 95% over objects",
            **(primary or {}),
        },
        "secondary": {
            "by_condition": measures,
            "photo_by_noun": per_noun,
            "length_normalised": length_norm,
            "model_prior": prior,
            "image_effect": effects,
            "speaker_pairs": pair_summary,
        },
        "descriptive": {
            "speaker_rigidity_by_object": rig,
            "speaker_rigidity_by_speaker": rig_by_speaker,
            "speaker_confidence": conf,
            "speaker_shape_matches_design": shape_ok,
            "model_perception": model_perc,
            "wording_flags": wording,
        },
        "exploratory": {
            "label": "exploratory: proposed after the old-score preview",
            "speaker_rigidity_x_classifier_all": {
                f"{k[0]}|{k[1]}": v for k, v in sorted(xtab.items())
            },
            "speaker_rigidity_x_classifier_long_objects": {
                f"{k[0]}|{k[1]}": v for k, v in sorted(xtab_long.items())
            },
            "model_perceived_rigidity_vs_photo_choice": model_rig_vs_choice,
        },
        "changes": changes,
        "checks": checks or ["all consistency checks passed"],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    t = out / "tables"
    write_csv(
        t / "agreement_by_condition.csv",
        [
            {
                "condition": c,
                "measure": k,
                "k": v["k"],
                "n": v["n"],
                "rate": v["rate"],
                "ci95_low": v.get("ci95_wilson", ["", ""])[0],
                "ci95_high": v.get("ci95_wilson", ["", ""])[1],
            }
            for c, m in measures.items()
            for k, v in m.items()
        ],
    )
    obj_rows = []
    for i in iids:
        row = {"code": meta[i]["code"], "item_id": i, "form": meta[i]["form"]}
        row.update({f"speaker_{s}": ref[i]["by_speaker"].get(s, "") for s in speakers})
        row.update({
            "pattern": ref[i]["pattern"],
            "majority": ref[i]["majority"] or "none",
            "acceptable_set": "|".join(ref[i]["acceptable"]),
        })
        for cond in conds:
            row[f"model_{cond}"] = ch[(cond, i)]
        if "photo" in conds:
            y = ref[i]["majority"]
            row.update({
                "P_photo_choice": round(P[("photo", i)][ch[("photo", i)]], 4),
                "P_photo_majority": round(P[("photo", i)][y], 4) if y else "",
                "model_photo_length_normalised": chl[("photo", i)],
                "model_generation_photo": gen("photo", i),
                "E_grey": effects[i].get("E_grey", ""),
                "E_noun_only": effects[i].get("E_noun_only", ""),
            })
        if i in perc:
            row.update({
                "model_perceived_shape": perc[i]["shape"],
                "model_perceived_rigidity": perc[i]["rigidity"],
            })
        row["speaker_rigidity"] = json.dumps(rig[i], ensure_ascii=False)
        obj_rows.append(row)
    write_csv(t / "per_object.csv", obj_rows)
    write_csv(t / "speaker_pairs.csv", pairs)
    write_csv(
        t / "model_probabilities.csv",
        [
            {
                "condition": c,
                "item_id": i,
                "candidate": k,
                "P_avg": round(P[(c, i)][k], 6),
                **{f"P_{nn}": round(Pn[(c, i, nn)][k], 6) for nn in nouns[i]},
                "P_avg_length_normalised": round(Pl[(c, i)][k], 6),
            }
            for c in conds
            for i in iids
            for k in order
        ],
    )
    if changes:
        write_csv(t / "changes_vs_compare_run.csv", changes["rows"])

    # Report.md (human-readable view of summary.json)
    L = [f"# Analysis report ({lang})", "",
         f"Run `{run}` · model {log.get('model')} · revision {log.get('revision_requested') or log.get('revision_resolved_on_hub')}"
         f" · transformers {log.get('transformers')} · {log.get('gpu')} · {log.get('date')}",
         f"Speakers: {', '.join(speakers)} · objects with a majority: {len(with_maj)}/{len(iids)} · "
         f"candidates ({len(order)}): {' '.join(order)}", "",
         "## Primary", "",
         f"Photo, forced choice = speaker majority: **{fmt(primary)}** (Wilson 95%, over objects)." if primary else "n/a", "",
         "## By condition", "", "| Condition | Forced choice = majority | In acceptable set (all) | Generation = majority | 個 choices |",
         "|---|---|---|---|---|"]
    for c, m in measures.items():
        L.append(f"| {c} | {fmt(m['forced_choice_vs_majority'])} | {fmt(m['forced_choice_in_acceptable_set_all_objects'])} | "
                 f"{fmt(m['generation_vs_majority'])} | {m['default_classifier_choices']['k']}/{m['default_classifier_choices']['n']} |")
    L += ["", "## Per object", "",
          "| Code | Object | Speakers | Pattern | Majority | Model photo | grey | noun | desc | Generation | E_grey |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in obj_rows:
        L.append(f"| {r['code']} | {r['form']} | {' '.join(r.get(f'speaker_{s}', '') for s in speakers)} | {r['pattern']} | "
                 f"{r['majority']} | {r.get('model_photo', '')} | {r.get('model_grey', '')} | {r.get('model_noun_only', '')} | "
                 f"{r.get('model_description', '')} | {r.get('model_generation_photo', '')} | {r.get('E_grey', '')} |")
    L += ["", "## Other secondary measures", ""]
    L += [f"- Photo, noun {nn} only: {fmt(v)}" for nn, v in per_noun.items()]
    if length_norm:
        L.append(f"- Length-normalised photo choice changes for {len(length_norm['objects_whose_photo_choice_changes'])} objects "
                 f"({', '.join(length_norm['objects_whose_photo_choice_changes']) or 'none'}); "
                 f"vs majority {fmt(length_norm['forced_choice_vs_majority'])}")
    for k, v in pair_summary.items():
        L.append(f"- Speaker × object pairs, {k.replace('_', ' ')}: {v['k']}/{v['n']} (pairs are not independent; no interval)")
    for cond, d in prior.items():
        for nn, v in d.items():
            L.append(f"- Model prior, {cond}, noun {nn}: " + ", ".join(f"{c} {p:.2f}" for c, p in v["top3"])
                     + f" (max difference across objects {v['max_abs_difference_across_objects']})")
    L += ["", "## Descriptive", "",
          f"- Speakers' shape judgments match the design: {shape_ok['k']}/{shape_ok['n']}",
          "- Speakers' rigidity (all objects designed rigid): " + "; ".join(f"{s}: {v}" for s, v in rig_by_speaker.items()),
          "- Speaker confidence (1–3): " + "; ".join(f"{s}: {v}" for s, v in conf.items())]
    if model_perc:
        L.append(f"- Model perception: shape {model_perc['shape_correct']['k']}/{model_perc['shape_correct']['n']}, "
                 f"count = 3 {model_perc['count_is_3']['k']}/{model_perc['count_is_3']['n']}, rigidity as designed "
                 f"{model_perc['rigidity_as_designed']['k']}/{model_perc['rigidity_as_designed']['n']}")
    L += [f"- Wording flag: {w['speaker_id']} {w['check']} natural={w['natural'] or 'blank'}" for w in wording]
    L += ["", "## Exploratory (proposed after the preview)", "",
          "- Speakers, rigidity × classifier, long objects: "
          + ", ".join(f"{k} ×{v}" for k, v in summary["exploratory"]["speaker_rigidity_x_classifier_long_objects"].items()),
          "- Model, perceived rigidity vs photo choice: "
          + ", ".join(f"{i}: {v['perceived_rigidity']} → {v['photo_choice']}" for i, v in model_rig_vs_choice.items())]
    if changes:
        L += ["", f"## Changes vs `{a.compare_run}`", "",
              f"- Candidates added: {' '.join(changes['candidates_added']) or 'none'}; removed: "
              f"{' '.join(changes['candidates_removed']) or 'none'}",
              f"- Choice changes: {len(changes['choice_changes'])}"]
        L += [f"  - {r['code']} {r['condition']}: {r['choice_before']} → {r['choice_now']}" for r in changes["choice_changes"]]
    L += ["", "## Checks", ""] + [f"- {c}" for c in summary["checks"]]
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Runs a model-side check of made-up noun candidates to check what classifier the model expects for each noun with no picture (noun only) and with a plain grey image.

A usable noun should leave the model near its default counter word (zh-TW 個; ja 個/つ) or spread out, not spiking on a specific shape, animate or container classifier (e.g., 本 張 條 根 匹 隻 位 瓶 ...).
Real nouns (鉛筆, 紙) are included as controls, and for these the model should pick their usual classifier to demonstrate that the scoring works as expected.

    python screen_nouns.py --model Qwen/Qwen2.5-VL-7B-Instruct --out results/noun_screen.csv
    python screen_nouns.py --dry-run --out results/noun_screen_dry.csv
"""
import argparse
import csv
import math
from pathlib import Path

from PIL import Image

from pilot_classifiers import DryRunBackend, HFBackend, sentence, softmax, task_prompt
from sheet_layout import CANDIDATES, DEFAULT_CLASSIFIER, LANGS, NONCE_CANDIDATES, SCREEN_CONTROLS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--extra-zh", default="", help="more Mandarin candidates, comma-separated")
    ap.add_argument("--extra-ja", default="", help="more Japanese candidates, comma-separated")
    ap.add_argument("--out", default="results/noun_screen.csv")
    ap.add_argument("--quant", choices=["4bit"], help="4-bit model loading for 8 GB GPUs")
    ap.add_argument("--max-side", type=int, default=768)
    a = ap.parse_args()
    if not (a.model or a.dry_run):
        ap.error("give --model or --dry-run")
    be = DryRunBackend() if a.dry_run else HFBackend(a.model, None, a.max_side, a.quant)
    extra = {"zh-TW": [x for x in a.extra_zh.split(",") if x], "ja": [x for x in a.extra_ja.split(",") if x]}
    grey = Image.new("RGB", (1024, 768), (128, 128, 128))
    rows = []
    for lang in LANGS:
        cands = CANDIDATES[lang] + ["位", "瓶"] if lang == "zh-TW" else CANDIDATES[lang] + ["人", "台"]
        nouns = [(n, "candidate") for n in NONCE_CANDIDATES[lang] + extra[lang]]
        nouns += [(n, f"control (expect {cl})") for n, cl in SCREEN_CONTROLS[lang].items()]
        for noun, kind in nouns:
            item = {"lang": lang, "description": ""}
            for cond, img in (("noun_only", None), ("grey", grey)):
                text = task_prompt(item, noun, cond)
                s = {c: be.score(text, sentence(lang, noun, c), img)[0] for c in cands}
                P = softmax(s)
                top = sorted(P.items(), key=lambda kv: -kv[1])[:3]
                ent = -sum(p * math.log(p) for p in P.values() if p > 0) / math.log(len(P))
                p_def = sum(P[c] for c in DEFAULT_CLASSIFIER[lang])
                flag = "" if kind != "candidate" else (
                    "ok" if top[0][0] in DEFAULT_CLASSIFIER[lang] or top[0][1] < 0.5 else f"spikes on {top[0][0]}")
                rows.append({"lang": lang, "noun": noun, "kind": kind, "condition": cond,
                             "top1": top[0][0], "P_top1": round(top[0][1], 3),
                             "top3": " ".join(f"{c}:{p:.2f}" for c, p in top),
                             "P_default": round(p_def, 3), "entropy_norm": round(ent, 3), "flag": flag})
                print(f"{lang:6} {noun:6} {cond:9} {rows[-1]['top3']:30} default={p_def:.2f} {flag or kind}")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", a.out)


if __name__ == "__main__":
    main()

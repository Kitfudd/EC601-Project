#!/usr/bin/env python3
"""Given filled answer sheets, fills the public speaker files (answer sheets stay private).

    python code/make_public_data.py --sheets ../classifier_pilot/speakers --out-dir data

Writes
  speakers_public.csv        one row per speaker x item: classifier answers, confidence, shape, rigidity
                             (same columns pilot_classifiers.py reads with --speakers <csv>)
  speaker_checks_public.csv  one row per speaker x check: sentence frame, model instruction, descriptions

Sheets with consent to take part AND consent to the public record are included.
Region is coarsened to the study population ("Taiwan"); a region that cannot be mapped stops the script, so nothing finer is published by accident. Free-text comments are left out unless --keep-comments is given (review them first).
"""
import argparse
import csv
import sys
from pathlib import Path

from openpyxl import load_workbook

from pilot_classifiers import read_speakers
from sheet_layout import DESCRIPTIONS, FIRST_ITEM_ROW, ORDER_A, SPEAKER_ROWS

TAIWAN = ["台灣", "臺灣", "Taiwan", "台北", "臺北", "新北", "基隆", "桃園", "新竹", "苗栗", "台中", "臺中",
          "彰化", "南投", "雲林", "嘉義", "台南", "臺南", "高雄", "屏東", "宜蘭", "花蓮", "台東", "臺東",
          "澎湖", "金門", "馬祖", "Taipei", "Taichung", "Tainan", "Kaohsiung", "Hsinchu", "Taoyuan"]
PUBLIC_FIELDS = ["speaker_id", "lang", "item_id", "code", "list", "noun", "preferred", "acceptable",
                 "confidence", "shape", "rigidity", "comment", "region", "reads", "public_ok"]


def coarse_region(raw):
    if any(t.lower() in raw.lower() for t in TAIWAN):
        return "Taiwan"
    sys.exit(f"Region '{raw}' is not mapped. Add a coarse mapping in make_public_data.py before publishing.")


def reads_label(raw):
    """'繁體 Traditional' -> 'Traditional'."""
    return raw.split()[-1] if raw else ""


def read_checks(sheet_path, lang, speaker_id):
    """Rows below the items: sentence frame, model instruction, one row per written description."""
    ws = load_workbook(sheet_path, data_only=True)[lang]
    first = FIRST_ITEM_ROW + len(ORDER_A) - 1 + 3 + 2      # same arithmetic as make_answer_sheet.py
    desc_key = {v: k for k, v in DESCRIPTIONS[lang].items()}
    rows = []
    for k in range(2 + len(set(desc_key.values()))):
        r = first + k
        text = ws.cell(row=r, column=2).value
        if not text:
            break
        text = str(text).strip()
        check = "sentence_frame" if k == 0 else "model_instruction" if k == 1 else f"description:{desc_key.get(text, '?')}"
        val = lambda c: "" if ws.cell(row=r, column=c).value is None else str(ws.cell(row=r, column=c).value).strip()
        rows.append({"speaker_id": speaker_id, "lang": lang, "check": check, "text": text,
                     "natural": val(4), "contains_classifier": val(5) if k >= 2 else "",
                     "better_wording": val(6)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheets", required=True, type=Path, help="folder of filled answer sheets (.xlsx), kept private")
    ap.add_argument("--out-dir", default=Path("data"), type=Path)
    ap.add_argument("--keep-comments", action="store_true")
    a = ap.parse_args()

    recs, _ = read_speakers(a.sheets)          # skips sheets without consent to take part
    public = [r for r in recs if r["public_ok"] == "Y"]
    left_out = sorted({r["speaker_id"] for r in recs} - {r["speaker_id"] for r in public})
    rows, n_comments = [], 0
    for r in public:
        n_comments += bool(r["comment"])
        rows.append({**{k: r[k] for k in PUBLIC_FIELDS if k in r},
                     "acceptable": "|".join(r["acceptable"]),
                     "comment": r["comment"] if a.keep_comments else "",
                     "region": coarse_region(r["region"]), "reads": reads_label(r["reads"])})
    checks = []
    for sid, lang, fname in sorted({(r["speaker_id"], r["lang"], r["file"]) for r in public}):
        checks += read_checks(a.sheets / fname, lang, sid)

    a.out_dir.mkdir(parents=True, exist_ok=True)
    for name, data, fields in (("speakers_public.csv", rows, PUBLIC_FIELDS),
                               ("speaker_checks_public.csv", checks, list(checks[0]) if checks else [])):
        with open(a.out_dir / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(data)
        print(f"wrote {a.out_dir / name} ({len(data)} rows)")
    print(f"speakers: {sorted({r['speaker_id'] for r in public})}; left out (no public consent): {left_out or 'none'}; "
          f"comments {'kept' if a.keep_comments else 'removed'}: {n_comments}")


if __name__ == "__main__":
    main()

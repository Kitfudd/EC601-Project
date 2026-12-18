#!/usr/bin/env python3
"""Writes items.csv (one row per photo per language) from sheet_layout.py.

The rows in Test A are filled based on two made-up nouns separated by '|'. The defaults are the first two unchecked
candidates and can be replaced with the speakers' choices:
    python make_items.py --zh 達莫,彼諾 --ja ダクス,ネモラ
"""
import argparse
import csv

from sheet_layout import DESCRIPTIONS, ITEMS, LANGS, NONCE_CANDIDATES, NOUNS

FIELDS = ["item_id", "code", "lang", "test", "pair_id", "object_id", "image", "noun", "description",
          "material", "form", "shape_class", "rigidity", "cl_type", "candidates", "speaker_majority", "notes"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zh", help="two Mandarin nonce nouns, comma-separated")
    ap.add_argument("--ja", help="two Japanese nonce nouns, comma-separated")
    ap.add_argument("--tests", default="A,C", help="tests to include, e.g. A")
    ap.add_argument("--out", default="items.csv")
    a = ap.parse_args()
    nonce = {"zh-TW": (a.zh.split(",") if a.zh else NONCE_CANDIDATES["zh-TW"][:2]),
             "ja": (a.ja.split(",") if a.ja else NONCE_CANDIDATES["ja"][:2])}
    rows = []
    for lang in LANGS:
        for it in [x for x in ITEMS if x["test"] in a.tests.split(",")]:
            noun = "|".join(n.strip() for n in nonce[lang]) if it["test"] == "A" else NOUNS[lang][it["noun_key"]]
            rows.append({
                "item_id": it["item_id"], "code": it["code"], "lang": lang, "test": it["test"], "pair_id": it["pair_id"],
                "object_id": it.get("object_id", it["item_id"]), "image": f"images/{it['item_id']}.jpg", "noun": noun,
                "description": DESCRIPTIONS[lang][it["desc_key"]], "material": it["material"],
                "form": it["form"], "shape_class": it["shape_class"], "rigidity": it["rigidity"],
                "cl_type": it["cl_type"], "candidates": "", "speaker_majority": "", "notes": ""})
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {a.out}; Test A nouns: {nonce}")


if __name__ == "__main__":
    main()

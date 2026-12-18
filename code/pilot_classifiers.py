#!/usr/bin/env python3
"""Classifier pilot (Taiwan Mandarin / zh-TW)

Answers the research question, "does a VLM's numeral classifier follow the image or the noun?" For each item and condition the script performs the following:
  1. Scores the completed counting sentence for every candidate classifier (takes the summed log-probability of every token of the reply and records token count for the length-normalised sensitivity check)
  2. Turns the scores into probabilities over the candidate set
  3. Generates a free answer and parses the classifier
In addition to the above, for the photo condition, the script asks a perception question (shape, rigidity, count).

Tests on the following conditions: photo, gray, noun_only (no image), description (written shape, no image).
Speaker references come from the filled answer sheets (--speakers DIR of .xlsx files) or from the items.csv column speaker_majority (e.g. provisional labels).

Usage
  python pilot_classifiers.py --items items.csv --speakers speakers/ --out-dir results_dry --dry-run
  python pilot_classifiers.py --items items.csv --speakers speakers/ --no-model --out-dir speakers_only
  python pilot_classifiers.py --items items.csv --speakers speakers/ --out-dir results_qwen7b \\
      --model Qwen/Qwen2.5-VL-7B-Instruct --check-tokens 3
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import platform
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from sheet_layout import (
    CANDIDATES,
    CODE_TO_ITEM,
    COLUMNS,
    DEFAULT_CLASSIFIER,
    FIRST_ITEM_ROW,
    LANGS,
    LIST_CELL,
    NOUN_CELLS,
    SENTENCE,
    SPEAKER_ROWS,
    noun_index,
)

CODE_VERSION = "4.2"

BLANK = "＿"
PROMPTS = {
    "zh-TW": "請在空格填入最合適的量詞，只回答完整的句子：{sentence}",
    "ja": "空欄に最も適切な助数詞を入れて、完成した文だけを答えてください：{sentence}",
}
DESCRIPTION_PREFIX = {
    "zh-TW": "桌上的東西：{desc}。",
    "ja": "机の上のもの：{desc}。",
}
PERCEPTION_PROMPT = {
    "zh-TW": (
        "請看圖片，回答三個問題。只用括號中的選項，並依照這個格式回答：形狀=…；軟硬=…；數量=…\n"
        "形狀（細長／扁平／小而厚）\n軟硬（硬／軟）\n數量（阿拉伯數字）"
    ),
    "ja": (
        "画像を見て、三つの質問に答えてください。括弧内の選択肢だけを使い、次の形式で答えてください："
        "形=…；硬さ=…；数=…\n形（細長い／平たい／小さく厚い）\n硬さ（硬い／柔らかい）\n数（算用数字）"
    ),
}
PERCEPTION_KEYS = {
    "zh-TW": ("形狀", "軟硬", "數量"),
    "ja": ("形", "硬さ", "数"),
}
SHAPE_WORDS = {
    "zh-TW": {"細長": "long", "扁平": "flat", "小而厚": "compact"},
    "ja": {"細長い": "long", "細長": "long", "平たい": "flat", "小さく厚い": "compact"},
}
RIGID_WORDS = {
    "zh-TW": {"硬": "rigid", "軟": "flexible"},
    "ja": {"硬い": "rigid", "柔らかい": "flexible"},
}
KANJI_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}
CONDITIONS = ["photo", "grey", "noun_only", "description"]


# ================================================================== 
# Items and speakers
# ==================================================================
def load_items(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]
    for r in rows:
        if r["lang"] not in LANGS:
            sys.exit(f"{r['item_id']}: lang must be one of {LANGS}")
        r["nouns"] = [n.strip() for n in r["noun"].split("|") if n.strip()]
        r["image_path"] = (Path(path).parent / r["image"]) if r["image"] else None
    return rows


def _cell(ws, ref):
    v = ws[ref].value
    return "" if v is None else str(v).strip()


def _key(v):
    """First word of a dropdown answer: 'long 細長' -> 'long'."""
    return str(v or "").strip().split(" ")[0].lower()


def read_speakers(path):
    """Return answer records from a folder of filled answer sheets (.xlsx) or a speakers.csv."""
    path = Path(path)
    recs, nonce_seen = [], defaultdict(set)
    if path.is_file() and path.suffix == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                r["acceptable"] = [a for a in r.get("acceptable", "").split("|") if a]
                recs.append(r)
        return recs, nonce_seen
    from openpyxl import load_workbook
    col = {k: i for i, (k, _) in enumerate(COLUMNS, 1)}
    for fp in sorted(path.glob("*.xlsx")):
        wb = load_workbook(fp, data_only=True)
        for lang in LANGS:
            if lang not in wb.sheetnames:
                continue
            ws = wb[lang]

            def meta(key):
                return _cell(ws, f"C{SPEAKER_ROWS[key]}")

            sid = meta("Speaker ID") or fp.stem
            list_no = _cell(ws, LIST_CELL) or "1"
            nouns = [_cell(ws, c) for c in NOUN_CELLS]
            rows = []
            for r in range(FIRST_ITEM_ROW, FIRST_ITEM_ROW + 50):
                code = _cell(ws, f"A{r}")
                pref = ws.cell(row=r, column=col["preferred"]).value
                if not code:
                    break
                if pref is None or str(pref).strip() == "":
                    continue
                item_id = CODE_TO_ITEM.get(code, code)
                acc = ws.cell(row=r, column=col["acceptable"]).value or ""
                n_idx = noun_index(item_id, list_no) if item_id.startswith("A_") else None
                rows.append({
                    "speaker_id": sid,
                    "lang": lang,
                    "item_id": item_id,
                    "code": code,
                    "list": list_no,
                    "noun": nouns[n_idx] if n_idx is not None and all(nouns) else "",
                    "preferred": str(pref).strip(),
                    "acceptable": [
                        a.strip()
                        for a in re.split(r"[,，、;；/\s]+", str(acc))
                        if a.strip()
                    ],
                    "confidence": str(ws.cell(row=r, column=col["confidence"]).value or "").strip()[:1],
                    "shape": _key(ws.cell(row=r, column=col["shape"]).value),
                    "rigidity": _key(ws.cell(row=r, column=col["rigidity"]).value),
                    "comment": str(ws.cell(row=r, column=col["comment"]).value or "").strip(),
                    "region": meta("Region"),
                    "reads": meta("Reads") if lang == "zh-TW" else "",
                    "public_ok": "Y" if meta("Consent public").upper().startswith("Y") else "N",
                    "file": fp.name,
                })
            if not rows:
                continue
            if not meta("Consent take part").upper().startswith("Y"):
                print(f"SKIPPED {fp.name} [{lang}]: consent to take part is not Y.", file=sys.stderr)
                continue
            nonce_seen[lang].update(n for n in nouns if n)
            recs.extend(rows)
    return recs, nonce_seen


def build_references(items, recs):
    """Per (lang, item): speaker counts, majority (None = variable), acceptable set, shape agreement."""
    by = defaultdict(list)
    for r in recs:
        by[(r["lang"], r["item_id"])].append(r)
    refs = {}
    for it in items:
        key = (it["lang"], it["item_id"])
        rs = by.get(key, [])
        counts = Counter(r["preferred"] for r in rs)
        n = len(rs)
        majority = None
        if n:
            top, k = counts.most_common(1)[0]
            if k * 2 > n:
                majority = top
        if it.get("speaker_majority"):
            majority = it["speaker_majority"]
        acceptable = set(counts)
        for r in rs:
            acceptable.update(r["acceptable"])
        if majority:
            acceptable.add(majority)
        shape_ok = [r["shape"] == it["shape_class"] for r in rs if r["shape"]]
        refs[key] = {"n": n, "counts": dict(counts), "majority": majority, "acceptable": acceptable,
                     "shape_agree": (sum(shape_ok), len(shape_ok)),
                     "source": "override" if it.get("speaker_majority") else ("speakers" if n else "none")}
    return refs


def candidate_lists(items, recs):
    cands = {lang: list(CANDIDATES[lang]) for lang in LANGS}
    extra = defaultdict(set)
    for it in items:
        for c in (
            [c for c in it.get("candidates", "").split("|") if c]
            + ([it["speaker_majority"]] if it.get("speaker_majority") else [])
        ):
            extra[it["lang"]].add(c)
    for r in recs:
        extra[r["lang"]].add(r["preferred"])
        extra[r["lang"]].update(r["acceptable"])
    added = {}
    for lang in LANGS:
        new = sorted(c for c in extra[lang] if c and c not in cands[lang])
        cands[lang] += new
        added[lang] = new
    return cands, added


# ================================================================== 
# Prompts and parsing
# ==================================================================
def sentence(lang, noun, cl):
    return SENTENCE[lang].format(noun=noun).replace(BLANK, cl)


def task_prompt(item, noun, condition):
    q = PROMPTS[item["lang"]].format(sentence=SENTENCE[item["lang"]].format(noun=noun))
    if condition == "description":
        q = DESCRIPTION_PREFIX[item["lang"]].format(desc=item["description"]) + q
    return q


def parse_classifier(text, cands):
    alts = "|".join(re.escape(c) for c in sorted(cands, key=len, reverse=True))
    m = re.search(rf"(?:三|3|３)\s*({alts})", text)
    return m.group(1) if m else "UNPARSED"


def _to_int(s):
    s = unicodedata.normalize("NFKC", s).strip()
    m = re.search(r"\d+", s)
    if m:
        return int(m.group())
    for ch in s:
        if ch in KANJI_NUM:
            return KANJI_NUM[ch]
    return None


def parse_perception(text, lang):
    ks, kr, kn = PERCEPTION_KEYS[lang]

    def field(key):
        m = re.search(rf"{re.escape(key)}\s*[=＝:：]\s*([^；;\n、]+)", text)
        return m.group(1).strip() if m else ""

    def lookup(val, table):
        for word in sorted(table, key=len, reverse=True):
            if word in val:
                return table[word]
        return "UNPARSED"

    shape_raw, rig_raw, num_raw = field(ks), field(kr), field(kn)
    return {
        "shape": lookup(shape_raw, SHAPE_WORDS[lang]) if shape_raw else "UNPARSED",
        "rigidity": lookup(rig_raw, RIGID_WORDS[lang]) if rig_raw else "UNPARSED",
        "count": _to_int(num_raw) if num_raw else None,
    }


def softmax(d):
    m = max(d.values())
    e = {k: math.exp(v - m) for k, v in d.items()}
    z = sum(e.values())
    return {k: v / z for k, v in e.items()}


# ================================================================== 
# Model backends
# ==================================================================
class HFBackend:
    def __init__(self, name, revision, max_side, quant=None):
        import torch
        import transformers
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        kw = {"revision": revision} if revision else {}
        self.proc = AutoProcessor.from_pretrained(name, **kw)
        if quant == "4bit":
            # Use 4-bit quantization on GPUs with limited memory (e.g. 8 GB)
            from transformers import BitsAndBytesConfig
            kw["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
        self.model = AutoModelForImageTextToText.from_pretrained(
            name, torch_dtype=torch.bfloat16, device_map="auto", **kw)
        self.model.eval()
        self.tok = getattr(self.proc, "tokenizer", None)
        # Track the image-batch format after the first processor call
        self.nested = None
        tmpl = getattr(self.proc, "chat_template", None) or getattr(self.tok, "chat_template", "") or ""

        # Resolve Hub revision for the run log so that failure does not prevent loading
        try:
            from huggingface_hub import HfApi
            resolved = HfApi().model_info(name, revision=revision or "main").sha
        except Exception:
            resolved = None
        try:
            import accelerate
            accelerate_version = accelerate.__version__
        except Exception:
            accelerate_version = None
        # Keep runtime and model metadata with the run for reproducibility
        self.info = {
            "model": name,
            "revision_requested": revision,
            "revision_loaded": getattr(self.model.config, "_commit_hash", None),
            "revision_resolved_on_hub": resolved,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "accelerate": accelerate_version,
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
            "chat_template_sha1": hashlib.sha1(str(tmpl).encode()).hexdigest(),
            "dtype": "bfloat16",
            "quantization": quant or "none",
            "max_side": max_side,
            "gpu_memory_gb": (
                round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1)
                if torch.cuda.is_available()
                else None
            ),
        }

    def _chat(self, text, has_image):
        content = ([{"type": "image"}] if has_image else []) + [{"type": "text", "text": text}]
        return self.proc.apply_chat_template(
            [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True)

    def _inputs(self, text, image):
        kw = {"text": [text], "return_tensors": "pt"}
        if image is None:
            return self.proc(**kw)
        if self.nested is None:
            # Try the flat image-batch format first and fall back to a nested batch if needed
            try:
                out = self.proc(images=[image], **kw)
                self.nested = False
                return out
            except Exception:
                self.nested = True
        return self.proc(images=[[image]] if self.nested else [image], **kw)

    def score(self, text, answer, image, want_tokens=False):
        torch = self.torch
        prompt = self._chat(text, image is not None)
        p_ids = self._inputs(prompt, image)["input_ids"][0]
        full = self._inputs(prompt + answer, image).to(self.model.device)
        ids = full["input_ids"][0]
        n = len(p_ids)
        if not torch.equal(ids[:n].cpu(), p_ids.cpu()):
            print("WARNING: prompt tokens change when the answer is appended "
                  f"(answer: {answer}); check with --check-tokens.", file=sys.stderr)
        with torch.no_grad():
            # Score each answer token from the logits at the preceding position
            logits = self.model(**full).logits[0, n - 1:-1].float()
        logp = torch.log_softmax(logits, dim=-1)
        tgt = ids[n:]
        lp = logp[torch.arange(len(tgt), device=logp.device), tgt].sum().item()
        toks = None
        if want_tokens and self.tok is not None:
            toks = [self.tok.decode([t]) for t in tgt.tolist()]
        return lp, len(tgt), toks

    def generate(self, text, image, max_new_tokens=40):
        prompt = self._chat(text, image is not None)
        inputs = self._inputs(prompt, image).to(self.model.device)
        with self.torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        new = out[:, inputs["input_ids"].shape[1]:]
        return self.proc.batch_decode(new, skip_special_tokens=True)[0].strip()

    def peak_memory_gb(self):
        if self.torch.cuda.is_available():
            return round(self.torch.cuda.max_memory_allocated() / 1e9, 2)
        return None


class DryRunBackend:
    """Random scores and answers: checks files, parsing and the summary without a model."""
    def __init__(self, seed=0):
        self.rng = random.Random(seed)
        self.info = {"model": "dry-run"}

    def score(self, text, answer, image, want_tokens=False):
        toks = list(answer) if want_tokens else None
        return -abs(self.rng.gauss(12, 3)), max(1, len(answer) // 2), toks

    def generate(self, text, image, max_new_tokens=40):
        if "形狀=" in text or "形=" in text:
            if "形狀" in text:
                return f"形狀={self.rng.choice(['細長', '扁平', '小而厚'])}；軟硬={self.rng.choice(['硬', '軟'])}；數量=3"
            return f"形={self.rng.choice(['細長い', '平たい', '小さく厚い'])}；硬さ={self.rng.choice(['硬い', '柔らかい'])}；数=3"
        m = re.search(r"[：:](.*)$", text)
        target = m.group(1) if m else text
        return target.replace(BLANK, self.rng.choice(["個", "條", "張", "本", "枚", "つ"]))

    def peak_memory_gb(self):
        return None


def load_image(path, max_side, dry_run):
    from PIL import Image
    if path is None or not Path(path).exists():
        if dry_run:
            return Image.new("RGB", (768, 512), (200, 180, 160))
        sys.exit(f"Image not found: {path}")
    img = Image.open(path).convert("RGB")
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    return img


# ================================================================== 
# Statistics and summary
# ==================================================================
def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fmt_prop(k, n):
    if n == 0:
        return "n/a (no speaker reference)"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.2f}  [Wilson 95% CI {lo:.2f}, {hi:.2f}]"


def summarize(items, refs, res, perc, cands, added, model_name, recs):
    L = [
        f"Classifier pilot summary — model: {model_name} — {datetime.datetime.now():%Y-%m-%d %H:%M}",
        "PILOT: measurement validation only; no claim about whether models use the image.",
        "",
    ]
    for lang in LANGS:
        its = [it for it in items if it["lang"] == lang]
        if not its:
            continue
        spk = sorted({r["speaker_id"] for r in recs if r["lang"] == lang})
        L.append(f"=== {lang} — speakers: {len(spk)} ({', '.join(spk) or 'none'}) ===")
        if added.get(lang):
            L.append(f"Candidates added from speakers/items: {' '.join(added[lang])}")
        with_maj = [it for it in its if refs[(lang, it["item_id"])]["majority"]]
        L.append(
            f"Items with a speaker majority: {len(with_maj)}/{len(its)}"
            + (
                ""
                if len(with_maj) == len(its)
                else "  (variable or missing: "
                + ", ".join(
                    it["item_id"]
                    for it in its
                    if not refs[(lang, it["item_id"])]["majority"]
                )
                + ")"
            )
        )
        sa = [refs[(lang, it["item_id"])]["shape_agree"] for it in its if it["test"] == "A"]
        k, n = sum(a for a, _ in sa), sum(b for _, b in sa)
        if n:
            L.append(f"Speakers' perceived shape matches intended class (Test A answers): {k}/{n}")

        for test, unit in (("A", "objects"), ("C", "items")):
            sub = [it for it in its if it["test"] == test]
            if not sub:
                continue
            L.append(f"-- Test {test} ({len(sub)} {unit}) --")
            for cond in CONDITIONS:
                rows = [res.get((lang, it["item_id"], cond)) for it in sub]
                rows = [r for r in rows if r]
                if not rows:
                    continue
                scored = [r for r in rows if refs[(lang, r["item_id"])]["majority"]]
                k = sum(r["choice"] == refs[(lang, r["item_id"])]["majority"] for r in scored)
                kg = sum(r["generated"] == refs[(lang, r["item_id"])]["majority"] for r in scored)
                ka = sum(r["choice"] in refs[(lang, r["item_id"])]["acceptable"] for r in scored)
                dflt = sum(r["choice"] in DEFAULT_CLASSIFIER[lang] for r in rows)
                parsed = sum(r["generated"] != "UNPARSED" for r in rows)
                L.append(f"  {cond:12} forced choice vs majority: {fmt_prop(k, len(scored))}")
                L.append(
                    f"  {'':12} generation vs majority:   {fmt_prop(kg, len(scored))}"
                    f"   parseable {parsed}/{len(rows)}"
                )
                L.append(
                    f"  {'':12} within acceptable set:    {ka}/{len(scored)}"
                    f"   default-classifier choices {dflt}/{len(rows)}"
                )
            ph = [res.get((lang, it["item_id"], "photo")) for it in sub]
            ph = [r for r in ph if r]
            if test == "A" and ph:
                nouns_used = list(json.loads(ph[0]["choice_by_noun"]))
                for nn in nouns_used:
                    sc = [r for r in ph if refs[(lang, r["item_id"])]["majority"]]
                    k = sum(
                        json.loads(r["choice_by_noun"]).get(nn)
                        == refs[(lang, r["item_id"])]["majority"]
                        for r in sc
                    )
                    L.append(
                        f"  Image, noun {nn} only: forced choice vs majority {fmt_prop(k, len(sc))}"
                    )
            changed = sum(r["choice"] != r["choice_len"] for r in ph)
            L.append(
                f"  Sensitivity check: photo choice changes under length-normalised scores "
                f"for {changed}/{len(ph)} items"
            )
            for other in ("grey", "noun_only"):
                es = [r[f"E_{other}"] for r in ph if r.get(f"E_{other}") not in (None, "")]
                if es:
                    L.append(f"  Image effect vs {other}: mean {sum(es) / len(es):+.3f}  "
                             f"(min {min(es):+.3f}, max {max(es):+.3f}, n={len(es)})")
            if test == "A":
                L.append(
                    f"  {'object':10} {'majority':10} {'photo':6} {'grey':6} "
                    f"{'noun':6} {'desc':6} {'E_grey':>7}"
                )
                for it in sub:
                    y = refs[(lang, it["item_id"])]["majority"] or "-"
                    ch = [res.get((lang, it["item_id"], c), {}).get("choice", "-") for c in CONDITIONS]
                    e = res.get((lang, it["item_id"], "photo"), {}).get("E_grey")
                    es = f"{e:+.3f}" if isinstance(e, float) else "n/a"
                    L.append(
                        f"  {it['item_id']:10} {y:10} "
                        + " ".join(f"{c:6}" for c in ch)
                        + f" {es:>7}"
                    )
            if test == "C":
                pairs = defaultdict(list)
                for it in sub:
                    pairs[it["pair_id"]].append(it)
                both, both_n, chg, chg_n = 0, 0, 0, 0
                for pid, members in sorted(pairs.items()):
                    maj = [refs[(lang, m["item_id"])]["majority"] for m in members]
                    mod = [
                        res[(lang, m["item_id"], "photo")]["choice"]
                        if (lang, m["item_id"], "photo") in res
                        else "?"
                        for m in members
                    ]
                    L.append(
                        f"  pair {pid}: speakers {' → '.join(x or '?' for x in maj)}"
                        f"   model {' → '.join(mod)}"
                    )
                    if all(maj):
                        both_n += 1
                        both += all(a == b for a, b in zip(maj, mod))
                        if len(set(maj)) > 1:
                            chg_n += 1
                            chg += len(set(mod)) > 1
                L.append(
                    "  Pairwise agreement (model matches speakers on both forms): "
                    f"{fmt_prop(both, both_n)}"
                )
                L.append(f"  Pair-change rate (model changes when speakers do): {chg}/{chg_n}")
        pr = [perc[(lang, it["item_id"])] for it in its if (lang, it["item_id"]) in perc]
        if pr:
            sh = sum(p["shape"] == p["intended_shape"] for p in pr)
            cnt = sum(p["count"] == 3 for p in pr)
            rg = [p for p in pr if p["intended_rigidity"]]
            rgk = sum(p["rigidity"] == p["intended_rigidity"] for p in rg)
            L.append(
                f"-- Perception check (photo) -- shape correct {sh}/{len(pr)}; "
                f"count = 3: {cnt}/{len(pr)}; rigidity correct {rgk}/{len(rg)}"
            )
            ok = [p for p in pr if p["shape"] == p["intended_shape"]]
            sc = [p for p in ok if refs[(lang, p["item_id"])]["majority"]]
            k = sum(
                res[(lang, p["item_id"], "photo")]["choice"]
                == refs[(lang, p["item_id"])]["majority"]
                for p in sc
            )
            L.append(
                f"   photo agreement on correctly perceived items: {fmt_prop(k, len(sc))}"
            )
        L.append("")
    return "\n".join(L)


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# ================================================================== 
# main
# ==================================================================
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True, type=Path)
    ap.add_argument("--speakers", type=Path, help="folder of filled answer sheets (.xlsx) or a speakers.csv")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--model", help="Hugging Face model id")
    ap.add_argument("--revision", help="model revision (commit hash) to pin")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-model", action="store_true", help="only merge and summarise speaker answers")
    ap.add_argument("--max-side", type=int, default=768)
    ap.add_argument("--quant", choices=["4bit"], help="load the model in 4-bit (8 GB GPUs); recorded in run_log.json")
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--tests", default="A,C", help="tests to run, e.g. A")
    ap.add_argument("--check-tokens", type=int, default=0, metavar="N",
                    help="print the scored token span for the first N items per language")
    args = ap.parse_args()
    if not (args.dry_run or args.no_model or args.model):
        ap.error("give --model, or use --dry-run / --no-model")

    langs = [l.strip() for l in args.langs.split(",") if l.strip()]
    tests = [t.strip() for t in args.tests.split(",") if t.strip()]
    items = [it for it in load_items(args.items) if it["lang"] in langs and it["test"] in tests]
    if not items:
        sys.exit("No items match --langs/--tests.")
    recs, nonce_seen = read_speakers(args.speakers) if args.speakers else ([], {})
    refs = build_references(items, recs)
    cands, added = candidate_lists(items, recs)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    for lang, nouns in nonce_seen.items():
        used = {n for it in items if it["lang"] == lang and it["test"] == "A" for n in it["nouns"]}
        if nouns and not nouns <= used:
            print(
                f"NOTE [{lang}]: speakers chose nonce nouns {sorted(nouns)} "
                f"but items.csv uses {sorted(used)}. "
                "Regenerate items.csv with make_items.py if they should match.",
                file=sys.stderr,
            )

    spk_rows = [{**r, "acceptable": "|".join(r["acceptable"])} for r in recs]
    write_csv(args.out_dir / "speakers.csv", spk_rows)
    write_csv(
        args.out_dir / "speakers_public.csv",
        [
            {k: v for k, v in r.items() if k != "file"}
            for r in spk_rows
            if r.get("public_ok", "Y") == "Y"
        ],
    )
    ref_rows = [
        {
            "lang": it["lang"],
            "item_id": it["item_id"],
            "n_speakers": refs[(it["lang"], it["item_id"])]["n"],
            "majority": refs[(it["lang"], it["item_id"])]["majority"] or "variable/none",
            "distribution": json.dumps(
                refs[(it["lang"], it["item_id"])]["counts"], ensure_ascii=False
            ),
            "acceptable": "|".join(
                sorted(refs[(it["lang"], it["item_id"])]["acceptable"])
            ),
            "source": refs[(it["lang"], it["item_id"])]["source"],
        }
        for it in items
    ]
    write_csv(args.out_dir / "speaker_reference.csv", ref_rows)
    if args.no_model:
        for r in ref_rows:
            print(
                f"{r['lang']:6} {r['item_id']:18} n={r['n_speakers']} "
                f"majority={r['majority']:14} {r['distribution']}"
            )
        return

    backend = (
        DryRunBackend()
        if args.dry_run
        else HFBackend(args.model, args.revision, args.max_side, args.quant)
    )
    model_name = backend.info["model"]
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    score_rows, choice_rows, perc_rows = [], [], []
    res, perc = {}, {}
    checked = Counter()
    for i, it in enumerate(items, 1):
        lang, iid = it["lang"], it["item_id"]
        C = cands[lang]
        img = load_image(it["image_path"], args.max_side, args.dry_run)
        from PIL import Image
        visuals = {
            "photo": img,
            "grey": Image.new("RGB", img.size, (128, 128, 128)),
            "noun_only": None,
            "description": None,
        }
        y = refs[(lang, iid)]["majority"]
        show = checked[lang] < args.check_tokens
        for cond in conditions:
            if cond == "description" and not it["description"]:
                continue
            P_sum, Pl_sum = defaultdict(float), defaultdict(float)
            by_noun = {}
            for noun in it["nouns"]:
                text = task_prompt(it, noun, cond)
                s, sl = {}, {}
                for c in C:
                    lp, nt, toks = backend.score(text, sentence(lang, noun, c), visuals[cond],
                                                 want_tokens=(show and cond == "photo"))
                    s[c], sl[c] = lp, lp / nt
                    score_rows.append({
                        "model": model_name,
                        "lang": lang,
                        "item_id": iid,
                        "test": it["test"],
                        "condition": cond,
                        "noun": noun,
                        "candidate": c,
                        "logprob": f"{lp:.4f}",
                        "n_tokens": nt,
                    })
                    if toks is not None:
                        print(f"[tokens] {lang} {iid} {noun} {c}: {toks}", file=sys.stderr)
                Pn = softmax(s)
                by_noun[noun] = max(Pn, key=Pn.get)
                for c, p in Pn.items():
                    P_sum[c] += p / len(it["nouns"])
                for c, p in softmax(sl).items():
                    Pl_sum[c] += p / len(it["nouns"])
            gen = backend.generate(task_prompt(it, it["nouns"][0], cond), visuals[cond])
            row = {
                "model": model_name,
                "lang": lang,
                "item_id": iid,
                "test": it["test"],
                "pair_id": it["pair_id"],
                "condition": cond,
                "speaker_majority": y or "",
                "choice": max(P_sum, key=P_sum.get),
                "choice_len": max(Pl_sum, key=Pl_sum.get),
                "P_choice": round(max(P_sum.values()), 4),
                "P_majority": round(P_sum[y], 4) if y else "",
                "choice_by_noun": json.dumps(by_noun, ensure_ascii=False),
                "generated": parse_classifier(gen, C),
                "generated_text": gen,
            }
            res[(lang, iid, cond)] = row
            choice_rows.append(row)
        if show:
            checked[lang] += 1
        for other in ("grey", "noun_only"):
            if y and (lang, iid, "photo") in res and (lang, iid, other) in res:
                e = res[(lang, iid, "photo")]["P_majority"] - res[(lang, iid, other)]["P_majority"]
                res[(lang, iid, "photo")][f"E_{other}"] = round(e, 4)
        if "photo" in conditions:
            ptxt = backend.generate(PERCEPTION_PROMPT[lang], visuals["photo"], max_new_tokens=60)
            p = parse_perception(ptxt, lang)
            prow = {"lang": lang, "item_id": iid, "intended_shape": it["shape_class"],
                    "intended_rigidity": it["rigidity"], **p, "text": ptxt}
            perc[(lang, iid)] = prow
            perc_rows.append(prow)
        print(f"[{i}/{len(items)}] {lang} {iid} done", file=sys.stderr)

    for r in choice_rows:
        r.setdefault("E_grey", "")
        r.setdefault("E_noun_only", "")
    write_csv(args.out_dir / "scores.csv", score_rows)
    write_csv(args.out_dir / "choices.csv", choice_rows)
    write_csv(args.out_dir / "perception.csv", perc_rows)
    summary = summarize(items, refs, res, perc, cands, added, model_name, recs)
    (args.out_dir / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    log = {
        **backend.info,
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "code_version": CODE_VERSION,
        "argv": sys.argv,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "conditions": conditions,
        "candidates": cands,
        "items_file": str(args.items),
        "n_items": len(items),
        "n_speaker_answers": len(recs),
        "peak_gpu_memory_gb": backend.peak_memory_gb(),
        "scoring": (
            "summed log-prob of every reply token; softmax over candidates; "
            "averaged over nonce nouns"
        ),
        "generation": "greedy, max_new_tokens=40 (perception: 60)",
        "sha256": fingerprints(args, items),
    }
    (args.out_dir / "run_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(summary)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprints(args, items):
    """SHA-256 of everything that determines a run's output (logging only)."""
    here = Path(__file__).resolve().parent
    files = {
        f"code/{n}": here / n
        for n in ("pilot_classifiers.py", "sheet_layout.py")
    }
    files["items"] = args.items
    if args.speakers:
        sp = Path(args.speakers)
        for p in ([sp] if sp.is_file() else sorted(sp.glob("*.xlsx"))):
            files[f"speakers/{p.name}"] = p
    for it in items:
        if it["image_path"] and Path(it["image_path"]).exists():
            files[f"images/{Path(it['image_path']).name}"] = it["image_path"]
    return {k: sha256_file(v) for k, v in sorted(files.items())}


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Figures for one analysed run.

    python code/make_figures.py --run-dir sprint-4/results --items data/items_A.csv [--no-titles]

Reads only what analyze.py wrote (analysis/summary.json and analysis/tables/) plus the item list
for object names. Writes <run>/analysis/figures/:
  fig1_probabilities  model probabilities per object, image shown, with the speakers' answers
  fig2_image_effect   E = P(majority | image) - P(majority | baseline) per object
  fig3_nouns          the choice scored with each made-up noun, and each noun's no-image prior
Each figure is saved as .png (300 dpi) and .svg (text as outlines), with a .csv twin that holds
exactly the plotted values. Static figures for print and slides: no hover layer, light mode only.
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
from matplotlib import transforms                     # noqa: E402
from matplotlib.lines import Line2D                   # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle  # noqa: E402

# Palette: validated with the dataviz validator ("#257de0,#f47230", light): every check passes;
# orange sits at 2.88:1 against white, so orange bars always carry direct labels and a CSV twin.
INK, INK2 = "#191919", "#666666"
GRID, AXIS = "#e7e7e7", "#c2c2c2"
ACCENT, SECOND, CONTEXT, TINT = "#257de0", "#f47230", "#bdbdbd", "#cce3fd"
FONTS = ["Noto Sans CJK TC", "Microsoft JhengHei", "PingFang TC", "Noto Sans CJK JP", "DejaVu Sans"]
ORDER = ["A_long_1", "A_long_2", "A_flat_1", "A_flat_2", "A_comp_1", "A_comp_2"]
CLASSES = ["long", "flat", "compact"]

_have = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
plt.rcParams.update({"font.family": [f for f in FONTS if f in _have] or ["DejaVu Sans"], "svg.fonttype": "path", "axes.unicode_minus": False,
                     "text.color": INK, "axes.edgecolor": AXIS, "xtick.color": INK2, "ytick.color": INK})


# ------------------------------------------------------------------ helpers
def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def name(meta, iid):
    form = meta[iid]["form"]
    return form[0].upper() + form[1:]


def hbar(ax, y, x0, x1, h, color, r_in=0.035):
    """Horizontal bar from the baseline x0 to the data end x1: square at the baseline, rounded data end.
    Call after the axes position and limits are final."""
    if x1 == x0:
        return
    fig = ax.figure
    bb = ax.get_position()
    (xa, xb), (ya, yb) = ax.get_xlim(), ax.get_ylim()
    ux = bb.width * fig.get_figwidth() / (xb - xa)     # inches per x unit
    uy = bb.height * fig.get_figheight() / abs(yb - ya)  # inches per y unit
    left, width = min(x0, x1), abs(x1 - x0)
    r = min(r_in, h * uy / 2, width * ux / 2)          # corner radius in inches
    ax.add_patch(FancyBboxPatch((left, y - h / 2), width, h, boxstyle=f"round,pad=0,rounding_size={r / ux}",
                                mutation_aspect=ux / uy, facecolor=color, edgecolor="none", lw=0, zorder=3))
    sq = min(width, r / ux)
    ax.add_patch(Rectangle((x0 if x1 > x0 else x0 - sq, y - h / 2), sq, h, facecolor=color,
                           edgecolor="none", lw=0, zorder=3))


def headline(fig, title, subtitle, titles, top=0.975):
    if not titles:
        return
    fig.text(0.04, top, title, fontsize=15, fontweight="bold", color=INK, va="top")
    fig.text(0.04, top - 0.052, subtitle, fontsize=10.5, color=INK2, va="top", linespacing=1.4)


def save(fig, out, stem):
    for ext, kw in (("png", {"dpi": 300}), ("svg", {"metadata": {"Date": None}})):
        fig.savefig(out / f"{stem}.{ext}", facecolor="white", **kw)
    plt.close(fig)


def argmax(P, order):
    best = max(P[c] for c in order)
    return next(c for c in order if P[c] == best)


# ------------------------------------------------------------------ figure 1
def fig1(out, meta, summary, probs, titles):
    cands, ref = summary["candidates"], summary["reference"]
    objs = [i for i in ORDER if i in summary["objects"]]
    fig = plt.figure(figsize=(10, 7.4))
    headline(fig, "What the model picks, and what the speakers picked",
             "Model probability for each classifier with the image shown (averaged over both made-up nouns).\n"
             "Three speakers who grew up in Taiwan; each dot is one speaker's preferred answer.", titles)
    top = 0.845 if titles else 0.975
    fig.legend(handles=[Patch(color=ACCENT, label="model's choice (highest probability)"),
                        Patch(color=CONTEXT, label="other classifiers (model's top four shown)"),
                        Line2D([], [], ls="", marker="o", ms=7, color=INK, label="one speaker's preferred answer")],
               loc="upper left", bbox_to_anchor=(0.035, top), ncol=3, frameon=False, fontsize=10,
               handlelength=1.2, columnspacing=1.6)
    w, gx, gy, left0, bottom0 = 0.205, 0.115, 0.12, 0.075, 0.075
    h = (top - 0.105 - bottom0 - gy) / 2
    rows_csv = []
    for ci, cls in enumerate(CLASSES):
        for ri, iid in enumerate([i for i in objs if meta[i]["shape_class"] == cls]):
            ax = fig.add_axes([left0 + ci * (w + gx), bottom0 + (1 - ri) * (h + gy), w, h])
            P = probs[("photo", iid)]
            choice = argmax(P, cands)
            prefs = Counter(ref[iid]["by_speaker"].values())
            show = sorted(cands, key=lambda c: -P[c])[:4]
            show = sorted(show + [c for c in prefs if c not in show], key=lambda c: -P[c])
            n = len(show)
            ax.set_xlim(0, 1)
            ax.set_ylim(n - 0.4, -0.6)
            for x in (0.25, 0.5, 0.75, 1.0):
                ax.axvline(x, color=GRID, lw=0.8, zorder=0)
            ax.axvline(0, color=AXIS, lw=1.1, zorder=4)
            blend = transforms.blended_transform_factory(ax.transAxes, ax.transData)
            for k, c in enumerate(show):
                hbar(ax, k, 0, P[c], 0.62, ACCENT if c == choice else CONTEXT)
                if c == choice or prefs.get(c):
                    ax.text(P[c] + 0.025, k, "<0.01" if P[c] < 0.005 else f"{P[c]:.2f}", va="center",
                            ha="left", fontsize=10.5, color=INK, zorder=5)
                for j in range(prefs.get(c, 0)):
                    ax.plot(1.12 + 0.085 * j, k, "o", ms=7, color=INK, transform=blend, clip_on=False)
                rows_csv.append({"object": meta[iid]["form"], "code": meta[iid]["code"], "classifier": c,
                                 "P_image_avg": round(P[c], 4), "speakers_preferring": prefs.get(c, 0),
                                 "model_choice": c == choice})
            ax.set_yticks(range(n), show, fontsize=14)
            ax.tick_params(axis="y", length=0, pad=6)
            ax.set_xticks([0, 0.5, 1], ["0", "0.5", "1"] if ri == 1 else [], fontsize=10)
            ax.tick_params(axis="x", length=0, pad=4)
            for s in ax.spines.values():
                s.set_visible(False)
            ps = sorted((P[c] for c in cands), reverse=True)
            tie = 3 if ps[0] - ps[2] < 0.02 else 2 if ps[0] - ps[1] < 0.02 else 0
            if tie:   # near tie among the top bars: bracket them and say so
                xb = ps[0] + 0.21
                ax.plot([xb - 0.02, xb, xb, xb - 0.02], [-0.3, -0.3, tie - 0.7, tie - 0.7], color=INK2, lw=1,
                        zorder=5)
                ax.text(xb + 0.03, (tie - 1) / 2, f"top {'three' if tie == 3 else 'two'}\nwithin 0.02",
                        va="center", ha="left", fontsize=9.5, color=INK2, linespacing=1.2)
            ax.set_title(f"{name(meta, iid)}  {meta[iid]['code']}", loc="left", fontsize=11.5,
                         fontweight="bold", color=INK, pad=8)
    fig.text(left0 + 1.5 * w + gx, 0.025, "Model probability", ha="center", fontsize=10.5, color=INK2)
    save(fig, out, "fig1_probabilities")
    write_csv(out / "fig1_probabilities.csv", rows_csv)


# ------------------------------------------------------------------ figure 2
def fig2(out, meta, summary, per_obj, titles):
    ref = summary["reference"]
    objs = [i for i in ORDER if i in summary["objects"] and ref[i]["majority"]]
    E = {i: (float(per_obj[i]["E_grey"]), float(per_obj[i]["E_noun_only"])) for i in objs}
    fig = plt.figure(figsize=(8.6, 5.0))
    headline(fig, "Does the image move the model toward the speakers' classifier?",
             "E = P(majority classifier | image) − P(same classifier | baseline). Positive: the image raises it.\n"
             "Ball left out: the speakers had no majority.", titles)
    top = 0.74 if titles else 0.90
    fig.legend(handles=[Patch(color=ACCENT, label="against a plain grey image"),
                        Patch(color=SECOND, label="against no image (noun only)")],
               loc="upper left", bbox_to_anchor=(0.035, top + 0.07), ncol=2, frameon=False, fontsize=10,
               handlelength=1.2, columnspacing=1.6)
    ax = fig.add_axes([0.25, 0.11, 0.70, top - 0.13])
    lo = min(min(v) for v in E.values()) - 0.08
    hi = max(max(v) for v in E.values()) + 0.09
    ax.set_xlim(min(lo, -0.12), hi)
    ax.set_ylim(len(objs) - 0.45, -0.55)
    for x in [t / 10 for t in range(-1, 6)]:
        if ax.get_xlim()[0] <= x <= ax.get_xlim()[1] and x != 0:
            ax.axvline(x, color=GRID, lw=0.8, zorder=0)
    ax.axvline(0, color=AXIS, lw=1.2, zorder=4)
    rows_csv = []
    for k, iid in enumerate(objs):
        for j, (val, col) in enumerate(zip(E[iid], (ACCENT, SECOND))):
            y = k - 0.17 + 0.34 * j
            hbar(ax, y, 0, val, 0.3, col)
            ax.text(val + (0.012 if val >= 0 else -0.012), y,
                    (f"{val:+.2f}" if abs(val) >= 0.01 else f"{val:+.3f}").replace("-", "−"),
                    ha="left" if val >= 0 else "right", va="center", fontsize=10, color=INK, zorder=5)
        rows_csv.append({"object": meta[iid]["form"], "code": meta[iid]["code"], "majority": ref[iid]["majority"],
                         "E_vs_grey_image": E[iid][0], "E_vs_noun_only": E[iid][1]})
    ax.set_yticks(range(len(objs)), [f"{name(meta, i)}   {ref[i]['majority']}" for i in objs], fontsize=12)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.set_xticks([t / 10 for t in range(-1, 6) if ax.get_xlim()[0] <= t / 10 <= ax.get_xlim()[1]])
    ax.set_xticklabels([f"{t:+.1f}".replace("-", "−").replace("+0.0", "0") for t in ax.get_xticks()], fontsize=10)
    ax.tick_params(axis="x", length=0, pad=4)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Change in the probability of the speakers' majority classifier", fontsize=10.5, color=INK2,
                  labelpad=8)
    save(fig, out, "fig2_image_effect")
    write_csv(out / "fig2_image_effect.csv", rows_csv)


# ------------------------------------------------------------------ figure 3
def fig3(out, meta, summary, probs, pnoun, nouns, titles):
    cands, ref = summary["candidates"], summary["reference"]
    objs = [i for i in ORDER if i in summary["objects"]]
    fig = plt.figure(figsize=(10.4, 5.6))
    headline(fig, "The choice depends on the made-up noun",
             "Left: the model's choice with the image shown, scored with each noun alone and with both averaged\n"
             "(the reported choice); ✓ = the speakers' majority. Right: probabilities with the noun alone, no image.",
             titles)
    top = 0.80 if titles else 0.93
    # ---- left: grid
    ax = fig.add_axes([0.03, 0.04, 0.60, top - 0.05])
    heads = [f"with {nouns[0]}", f"with {nouns[1]}", "reported\n(average)", "speakers'\nmajority"]
    ncol, nrow = len(heads), len(objs)
    ax.set_xlim(0, 1.75 + ncol)
    ax.set_ylim(nrow + 0.2, -1.1)
    ax.axis("off")
    for c, hd in enumerate(heads):
        ax.text(2.25 + c, -0.55, hd, ha="center", va="center", fontsize=10, color=INK2, linespacing=1.2)
    ax.plot([0, 1.75 + ncol], [-0.05, -0.05], color=AXIS, lw=1.0)
    rows_csv = []
    for r, iid in enumerate(objs):
        y = r + 0.45
        maj = ref[iid]["majority"]
        per = [argmax(pnoun[(iid, nn)], cands) for nn in nouns] + [argmax(probs[("photo", iid)], cands)]
        ax.text(0.05, y, f"{name(meta, iid)}", ha="left", va="center", fontsize=11.5, color=INK)
        for c, val in enumerate(per):
            if val == maj:
                ax.add_patch(FancyBboxPatch((1.83 + c, y - 0.36), 0.84, 0.72, boxstyle="round,pad=0,rounding_size=0.08",
                                            facecolor=TINT, edgecolor="none"))
                ax.text(2.48 + c, y, "✓", ha="center", va="center", fontsize=10, color=INK)
            ax.text(2.25 + c, y, val, ha="center", va="center", fontsize=15, color=INK)
        ax.text(2.25 + 3, y, maj or "none", ha="center", va="center", fontsize=15 if maj else 10.5,
                color=INK if maj else INK2)
        if r < nrow - 1:
            ax.plot([0, 1.75 + ncol], [r + 0.95, r + 0.95], color=GRID, lw=0.8)
        rows_csv.append({"object": meta[iid]["form"], "code": meta[iid]["code"],
                         f"choice_{nouns[0]}": per[0], f"choice_{nouns[1]}": per[1], "choice_reported": per[2],
                         "speaker_majority": maj or "none", "depends_on_noun": per[0] != per[1]})
    # ---- right: no-image prior per noun
    prior_rows = []
    for k, nn in enumerate(nouns):
        bx = fig.add_axes([0.72, 0.10 + (1 - k) * ((top - 0.12) / 2), 0.22, (top - 0.12) / 2 - 0.11])
        P = probs[("noun_only", nn)]
        show = sorted(cands, key=lambda c: -P[c])[:4]
        bx.set_xlim(0, 0.6)
        bx.set_ylim(len(show) - 0.4, -0.6)
        for x in (0.2, 0.4, 0.6):
            bx.axvline(x, color=GRID, lw=0.8, zorder=0)
        bx.axvline(0, color=AXIS, lw=1.1, zorder=4)
        for j, c in enumerate(show):
            hbar(bx, j, 0, P[c], 0.6, ACCENT if j == 0 else CONTEXT)
            bx.text(P[c] + 0.015, j, f"{P[c]:.2f}", va="center", fontsize=10, color=INK, zorder=5)
            prior_rows.append({"noun": nn, "classifier": c, "P_noun_only": round(P[c], 4), "rank": j + 1})
        bx.set_yticks(range(len(show)), show, fontsize=13)
        bx.tick_params(axis="y", length=0, pad=5)
        bx.set_xticks([0, 0.2, 0.4, 0.6], ["0", "0.2", "0.4", "0.6"] if k == 1 else [], fontsize=9.5)
        bx.tick_params(axis="x", length=0, pad=3)
        for s in bx.spines.values():
            s.set_visible(False)
        bx.set_title(f"{nn}, no image", loc="left", fontsize=11.5, fontweight="bold", pad=6)
    save(fig, out, "fig3_nouns")
    write_csv(out / "fig3_nouns.csv", rows_csv)
    write_csv(out / "fig3_noun_only_prior.csv", prior_rows)


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--items", required=True, type=Path)
    ap.add_argument("--no-titles", action="store_true", help="leave out titles (for the poster, which has captions)")
    a = ap.parse_args()
    an = a.run_dir / "analysis"
    summary = json.loads((an / "summary.json").read_text(encoding="utf-8"))
    lang = summary["language"]
    meta = {r["item_id"]: r for r in load_csv(a.items) if r["lang"] == lang and r["test"] == "A"}
    nouns = meta[summary["objects"][0]]["noun"].split("|")
    probs, pnoun = {}, {}
    for r in load_csv(an / "tables" / "model_probabilities.csv"):
        probs.setdefault((r["condition"], r["item_id"]), {})[r["candidate"]] = float(r["P_avg"])
        if r["condition"] == "photo":
            for nn in nouns:
                pnoun.setdefault((r["item_id"], nn), {})[r["candidate"]] = float(r[f"P_{nn}"])
        if r["condition"] == "noun_only" and r["item_id"] == summary["objects"][0]:
            for nn in nouns:   # identical for every object (checked in analyze.py)
                probs.setdefault(("noun_only", nn), {})[r["candidate"]] = float(r[f"P_{nn}"])
    per_obj = {r["item_id"]: r for r in load_csv(an / "tables" / "per_object.csv")}
    out = an / "figures"
    out.mkdir(parents=True, exist_ok=True)
    t = not a.no_titles
    fig1(out, meta, summary, probs, t)
    fig2(out, meta, summary, per_obj, t)
    fig3(out, meta, summary, probs, pnoun, nouns, t)
    print(f"wrote {out}: " + ", ".join(sorted(p.name for p in out.iterdir())))


if __name__ == "__main__":
    main()

# Analysis report (zh-TW)

Run `sprint-4/results` · model Qwen/Qwen2.5-VL-7B-Instruct · revision cc594898137f460bfe9f0759e9844b3ce807cfb5 · transformers 5.26.0 · NVIDIA L4
Speakers: ZH1, ZH2, ZH3 · objects with a majority: 5/6 · candidates (16): 個 條 根 張 片 塊 顆 團 支 隻 捲 卷 捆 束 坨 粒

## Primary

Photo, forced choice = speaker majority: **1/5 [0.04, 0.62]** (Wilson 95%, over objects).

## By condition

| Condition | Forced choice = majority | In acceptable set (all) | Generation = majority | 個 choices |
|---|---|---|---|---|
| photo | 1/5 [0.04, 0.62] | 6/6 [0.61, 1.00] | 0/5 [0.00, 0.43] | 0/6 |
| grey | 0/5 [0.00, 0.43] | 0/6 [0.00, 0.39] | 0/5 [0.00, 0.43] | 0/6 |
| noun_only | 1/5 [0.04, 0.62] | 4/6 [0.30, 0.90] | 0/5 [0.00, 0.43] | 0/6 |
| description | 1/5 [0.04, 0.62] | 6/6 [0.61, 1.00] | 0/5 [0.00, 0.43] | 0/6 |

## Per object

| Code | Object | Speakers | Pattern | Majority | Model photo | grey | noun | desc | Generation | E_grey |
|---|---|---|---|---|---|---|---|---|---|---|
| A02 | straight rod | 根 條 條 | 2–1 | 條 | 根 | 隻 | 塊 | 根 | 根 | 0.2746 |
| A06 | tapered rod | 根 條 條 | 2–1 | 條 | 根 | 隻 | 塊 | 根 | 根 | 0.0753 |
| A04 | round disc | 片 片 片 | 3–0 | 片 | 塊 | 隻 | 塊 | 塊 | 個 | 0.162 |
| A01 | square tile | 片 片 片 | 3–0 | 片 | 塊 | 隻 | 塊 | 塊 | 塊 | -0.0624 |
| A05 | ball | 顆 坨 個 | 1–1–1 | none | 顆 | 隻 | 塊 | 顆 | 個 |  |
| A03 | cube | 塊 塊 塊 | 3–0 | 塊 | 塊 | 隻 | 塊 | 塊 | 個 | 0.3973 |

## Other secondary measures

- Photo, noun 諾巴 only: 1/5 [0.04, 0.62]
- Photo, noun 普奈 only: 2/5 [0.12, 0.77]
- Length-normalised photo choice changes for 0 objects (none); vs majority 1/5 [0.04, 0.62]
- Speaker × object pairs, match seen noun: 6/18 (pairs are not independent; no interval)
- Speaker × object pairs, match avg: 6/18 (pairs are not independent; no interval)
- Speaker × object pairs, seen noun choice in speaker set: 8/18 (pairs are not independent; no interval)
- Model prior, grey, noun 諾巴: 隻 0.25, 個 0.24, 塊 0.19 (max difference across objects 0.0)
- Model prior, grey, noun 普奈: 塊 0.17, 根 0.17, 支 0.13 (max difference across objects 0.0)
- Model prior, noun_only, noun 諾巴: 個 0.34, 隻 0.20, 塊 0.18 (max difference across objects 0.0)
- Model prior, noun_only, noun 普奈: 塊 0.43, 顆 0.16, 隻 0.09 (max difference across objects 0.0)

## Descriptive

- Speakers' shape judgments match the design: 18/18
- Speakers' rigidity (all objects designed rigid): ZH1: {'rigid': 5, 'unclear': 1}; ZH2: {'flexible': 3, 'unclear': 2, 'rigid': 1}; ZH3: {'flexible': 4, 'rigid': 2}
- Speaker confidence (1–3): ZH1: [3, 3, 3, 3, 3, 2]; ZH2: [3, 2, 3, 3, 2, 2]; ZH3: [1, 1, 1, 1, 1, 1]
- Model perception: shape 6/6, count = 3 6/6, rigidity as designed 4/6
- Wording flag: ZH1 model_instruction natural=N
- Wording flag: ZH1 description:tile natural=blank

## Exploratory (proposed after the preview)

- Speakers, rigidity × classifier, long objects: flexible|條 ×3, rigid|根 ×1, rigid|條 ×1, unclear|根 ×1
- Model, perceived rigidity vs photo choice: A_long_1: flexible → 根, A_long_2: flexible → 根, A_flat_1: rigid → 塊, A_flat_2: rigid → 塊, A_comp_1: rigid → 顆, A_comp_2: rigid → 塊

## Checks

- all consistency checks passed

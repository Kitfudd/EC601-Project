# Findings: v2 run (Sprint 4)

This is the framing the poster, video, decks and README all reuse. Every number comes from `sprint-4/results/analysis/`, mainly `summary.json`; where a number comes from one of the `tables/` files instead, the table is named. Figures are in `analysis/figures/`.

## Summary

In this pilot, Qwen2.5-VL-7B-Instruct was shown a rendered image of each object. On the five objects where most of the three Taiwan Mandarin speakers agreed on a classifier, the model chose that classifier for one: the cube (1/5; Wilson 95% interval 0.04–0.62). Every choice it made was one that at least one speaker gave as preferred or acceptable (6/6). It agreed most with the one speaker who judged the objects rigid: 4 of 6 objects, against 1 of 6 for each of the other two speakers (`tables/speaker_pairs.csv`).

The result is fragile:
- Scored with each made-up noun on its own, the match is 1/5 with 諾巴 and 2/5 with 普奈. Three of the six choices change with the noun.
- The disc is a near tie: 塊 0.268, 個 0.267, 片 0.251 (`tables/model_probabilities.csv`).
- The nouns are not neutral for the model. With no image, 普奈 puts 0.43 on 塊, so the one match is also what the model chooses with no image at all.

With six designed objects, one model and three speakers, these results describe a measurement check. They are not evidence about vision-language models, or about Mandarin speakers, in general.

## What the pilot showed about the method

1. **Nouns.** Screen made-up nouns against the model before freezing them, and drop any that, with no image, put a large share of probability on one specific classifier. 普奈 would have failed this check, since 0.43 of its no-image probability sits on 塊.
2. **Scoring.** Report the choice for each noun and the margin between the top choices, not only the noun-averaged choice. Use more nouns.
3. **Stimuli.** The renders were meant to look rigid, but two of the three speakers judged several of them soft (ZH2: 3 of 6, ZH3: 4 of 6). Add material cues, or vary rigidity on purpose. *Exploratory:* on the long objects, every "soft" judgment came with 條. The model called both rods soft, yet still chose 根 for them. 根 is also used for some soft things (hair, noodles), so softness alone does not explain the choices.
4. **Reference.** A majority of three is fragile. Use more speakers and a fixed list of candidate classifiers, and add a second model.

## Compared with the first run in Sprint 3

The initial run compared the model with one speaker (ZH1): 4 of 6. In the sprint 4 run, the model's agreement with ZH1 alone is also 4 of 6 (`tables/speaker_pairs.csv`). So the drop to 1/5 comes mainly from the new reference (the majority of three speakers), not from a change in what the model does. Object by object, sprint 4 reproduces sprint 3 against ZH1: the counts match in all four conditions and for each noun, and the image effects agree to within 0.01 (sprint 3 printed them to 2 decimals). The only changed choice is the disc (個 → 塊), a near tie.

## Key numbers

| Measure | Value | In `summary.json` |
|---|---|---|
| Image shown: choice = majority (primary) | 1/5 [0.04, 0.62] | `primary` |
| Image shown: choice in speakers' acceptable set | 6/6 | `secondary.by_condition.photo` |
| Free answer = majority | 0/5 | `secondary.by_condition.photo` |
| Written description / noun only / grey image | 1/5 / 1/5 / 0/5 | `secondary.by_condition` |
| Per noun: 諾巴 / 普奈 | 1/5 / 2/5 | `secondary.photo_by_noun` |
| Length-normalised scoring | no choice changes | `secondary.length_normalised` |
| Image effect vs grey (rod, tapered rod, disc, tile, cube) | +0.27, +0.08, +0.16, −0.06, +0.40 | `secondary.image_effect` |
| Image effect vs noun only (same order) | +0.27, +0.07, +0.22, −0.002, +0.27 | `secondary.image_effect` |
| No-image prior, top choice: 諾巴 / 普奈 | 個 0.34 / 塊 0.43 | `secondary.model_prior.noun_only` |
| Speakers' shape judgments match the design | 18/18 | `descriptive` |
| Model's rigidity judgments match the design | 4/6 (both rods called soft) | `descriptive.model_perception` |

## What not to claim

- That the model "can" or "cannot" use classifiers, or anything about vision-language models in general.
- That softness explains the speakers' choices. It is an interpretation, and the analysis that supports it is exploratory.
- That the image effect proves the model uses the picture. E is descriptive, and the grey and noun-only baselines carry the noun priors described above.
- Any p-value, or any "first" claim.

# Numeral classifiers in a vision-language model

Mandarin counts objects with a classifier chosen partly by shape: for instance 條 generally corresponds to long, flexible objects, 片 to flat objects, 顆 to small, round objects, etc.
This project asks whether Qwen2.5-VL-7B-Instruct picks the classifier native speakers pick when only the picture says what the object is like. Made-up nouns are meant to ensure that the model can only infer the counter word from the visual input, which comes in the form of pictures of six rendered objects: a rod, tapered rod, disc, tile, ball and cube.

## Results Summary

With the image shown, the model's choice matched the three speakers' majority on 1 of 5 objects: the cube (Wilson 95% interval 0.04–0.62; the ball has no majority). Every choice was one that at least one speaker accepted (6 of 6).
- **Noun dependence:** scored with each made-up noun alone, the match is 1 of 5 with 諾巴 and 2 of 5 with 普奈, and three of the six choices change with the noun.
- **Noun priors:** with no image, 普奈 puts 0.43 of its probability on 塊, so the one match is also the model's choice with no image at all.
- **Image effect:** compared with a grey image, the image gave the speakers' answer more probability for 4 of 5 objects, but that answer became the model's choice only for the cube.
- **Against the poster v1 reference:** against ZH1 alone, the model matches 4 of 6 objects, as in sprint 3. The lower headline comes mainly from the three-speaker reference.

## Layout

| Folder | Contents |
|---|---|
| `code/` | Pipeline (`pilot_classifiers.py`), frozen analysis (`analyze.py`), public-data export, answer-sheet, and stimulus builders |
| `notebooks/` | `run_in_colab.ipynb`: the GPU run (A100 or L4) |
| `data/` | `items_A.csv`, the six images, anonymized speaker answers (`speakers_public.csv`), and wording checks |
| `docs/` | `Nathan_Xu_601_Poster.pdf`, `PROCEDURE.md` (design, analysis plan, deviations), `FINDINGS.md`, `REFERENCES.md` |
| `sprint-1/` … `sprint-4/` | One folder per sprint with the sprint deck and any results |

## Reproduce

```bash
pip install -r requirements.txt
# pipeline check without a GPU (random scores)
python code/pilot_classifiers.py --items data/items_A.csv --tests A --langs zh-TW \
    --speakers data/speakers_public.csv --dry-run --out-dir results/_dry
python code/analyze.py --run-dir sprint-4/results --speakers data/speakers_public.csv \
    --items data/items_A.csv --checks data/speaker_checks_public.csv
# figures from a finished analysis
python code/make_figures.py --run-dir sprint-4/results --items data/items_A.csv
```
The model run itself is `notebooks/run_in_colab.ipynb` and is pinned to transformers 5.26.0 and to model revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`.
# Research procedure

Classifier pilot, Test A (rendered objects), Taiwan Mandarin. Sections 6 and 7 were frozen before the v2 run. Sections 1–5 describe the procedure as run; they were written after the run and change nothing in sections 6 and 7.

## 1. Question and design

Does Qwen2.5-VL-7B-Instruct choose the Mandarin numeral classifier that native Taiwan Mandarin speakers choose, when only a picture shows what the object is like?

- **Test A (this pilot):** six rendered objects. The model sees each object with two made-up nouns under four inputs (section 5); each speaker sees each object once, with one noun. The speakers' preferred classifiers are the reference (section 6).
- **Scope:** a measurement check of the test itself, with six designed objects, one model and three speakers. It does not test vision-language models, or Mandarin speakers, in general.
- **Not run:** Test C (photos of real objects: paper, cucumber, string) and the Japanese version.

## 2. Stimuli

- `code/render_stimuli.py` renders each image with a small signed-distance-field ray marcher (numpy and Pillow, no randomness). Each image is 1024 × 768 px and shows three identical objects on a plain surface, matching 三 ("three") in the sentence.
- Every image uses the same matte clay colour, camera, light and surface. Only the shape changes.
- Objects (item id, blind code on the sheets): straight rod (A_long_1, A02), tapered rod (A_long_2, A06), round disc (A_flat_1, A04), square tile (A_flat_2, A01), ball (A_comp_1, A05), cube (A_comp_2, A03). All six were designed to be rigid.
- Renders were chosen because a text-to-image model did not reliably draw three identical objects and open image datasets did not fit the controlled design.
- Each object also has a written description for the description input, for example 細長、圓柱形、硬的東西 ("a long, cylindrical, hard thing") for the rod (`data/items_A.csv`).

## 3. Made-up nouns

- The sentence frame is 桌上有三＿{noun}。 ("On the table there are three ＿ {noun}."). A made-up noun is meant to carry no hint about the classifier, so that the picture is the cue.
- Five candidates were drafted: 普古, 諾巴, 巴可, 普奈 and 彼諾. Others were dropped for resembling real words or names (`code/sheet_layout.py`).
- One speaker, who did not complete a scored sheet, screened the candidates in person and narrowed them to 諾巴 (nuòbā) and 普奈 (pǔnài).
- `code/screen_nouns.py` measures the model's no-image and grey-image preferences for each candidate, with real nouns as controls. No output of a model-side screen is on record (see 7.3).
- Each speaker sees each noun once per shape class. List 1 pairs 諾巴 with A02, A04 and A05, and 普奈 with A01, A03 and A06; List 2 swaps the nouns and reverses the order. The model is scored with both nouns for every object.

## 4. Speakers and answer sheets

- Three native speakers who grew up in Taiwan (ZH1–ZH3). ZH1 and ZH3 used List 1; ZH2 used List 2.
- The sheets (`code/make_answer_sheet.py`) are bilingual (Mandarin and English) and use blind object codes. Each row shows a picture and the sentence with its made-up noun. No classifier list or example answer is shown.
- For each object, speakers give:
  - the classifier they would most naturally use (one)
  - other acceptable classifiers (optional)
  - confidence, from 1 to 3
  - shape (long, flat, compact, other, unclear) and rigidity (rigid, flexible, unclear), as the picture looks to them
- A checks section asks whether the sentence frame, the model instruction and each description read naturally, and whether each contains a classifier.
- Consent has two parts: taking part, and having anonymized individual answers posted publicly. All three speakers agreed to both.
- `code/make_public_data.py` writes the public files: speaker codes only, region reduced to "Taiwan", and comments dropped. The filled sheets are not published.

## 5. Model evaluation

- **Model:** Qwen2.5-VL-7B-Instruct, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, bfloat16, Hugging Face transformers 5.26.0, on a Colab L4 GPU (`notebooks/run_in_colab.ipynb`). Images are scaled to at most 768 px on the long side.
- **Instruction:** 請在空格填入最合適的量詞，只回答完整的句子：{sentence} ("Fill the blank with the most suitable classifier and answer with the complete sentence only").
- **Inputs:**
  - *image:* the render
  - *grey image:* a uniform grey image (RGB 128, 128, 128) of the same size
  - *noun only:* no image
  - *written description:* no image; 桌上的東西：{description}。 ("The thing on the table: {description}.") placed before the instruction
- **Forced choice:** for each candidate classifier, the completed sentence is scored as the model's reply. The score is the summed log-probability of the reply's tokens (section 6). A token check confirms that each scored span runs from 桌 to 。.
- **Candidates:** the 14 classifiers in `code/sheet_layout.py`, plus every classifier a speaker wrote (16 in v2).
- **Free answer:** greedy decoding, at most 40 new tokens, with 諾巴; the classifier is parsed from the reply.
- **Perception check:** the model is asked for the object's shape (long, flat, compact), rigidity (hard, soft) and count, with greedy decoding and at most 60 new tokens.
- **Record:** each run logs the code version, the command, library versions, the model commit resolved on the Hub, and SHA-256 fingerprints of the code, items, images and speaker file (`run_log.json`).

## 6. Analysis plan

The plan is implemented in `code/analyze.py`, and every number reported comes from the `analysis/summary.json` that script writes.

**Units**
- Six rendered objects with object codes A01-A06.
- Three Taiwanese speakers ZH1-ZH3.
- The model used is Qwen2.5-VL-7B-Instruct, bfloat16, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, transformers 5.26.0.

**Reference**
- *Majority:* a classifier given as the preferred answer by more than half of the speakers (2 or 3 of 3). An object without a majority has no reference for majority-based measures.
- *Acceptable set:* every classifier that any speaker gave, either as preferred or as also acceptable.

**Model choice**
For each object, condition, and made-up noun, a candidate is scored as follows:
1. Its score is the summed log-probability of the completed sentence.
2. Scores are turned into probabilities with a softmax over the candidate set.
3. Probabilities are averaged over the two nouns (諾巴, 普奈).
4. The choice is the candidate with the highest average probability.

Candidates are the 14 listed in `code/sheet_layout.py` in addition to every classifier a speaker wrote (these include 坨 and 粒). Probabilities are recomputed from the raw log-probabilities in `scores.csv` and checked against `choices.csv`.

**Primary measure**
In the photo condition, the primary measure is the share of objects with a majority where the model's choice equals the majority, k/n, with a Wilson 95% interval over objects. The objects were designed, not sampled, so the interval describes uncertainty and thus does not support inference about other objects.

**Secondary measures**
1. *Acceptable set:* the photo choice lies in the object's acceptable set (all six objects).
2. *Generation:* the classifier parsed from the model's greedy answer (prompted with 諾巴) equals the majority (also reports parse rate).
3. *Written description:* the primary measure, with the written description in place of the image.
4. *Model prior:* the grey-image and noun-only inputs are identical for every object. Each is therefore reported once per noun as a probability distribution (top three), not as six per-object scores. The script checks that the inputs really are identical.
5. *Image effect per object:*
   - E_grey = P(y | photo) − P(y | grey)
   - E_noun = P(y | photo) − P(y | noun only)
   - y is the majority classifier. For an object without a majority, E is reported for each classifier a speaker preferred.
6. *Per noun:* the primary measure, using each noun's own probabilities.
7. *Speaker × object pairs (18):* does the model's photo choice, for the noun that speaker actually saw, equal that speaker's preferred classifier? The same comparison is also made with the noun-averaged choice, plus whether the choice lies in that speaker's preferred-or-acceptable set. These are reported as counts only, because pairs are not independent.
8. *Length-normalised check:* choices are recomputed with log-probabilities divided by token count. The report lists the objects whose photo choice changes and gives the primary measure under this scoring.

**Descriptive**
- Speaker agreement per object (3-0, 2-1, 1-1-1).
- Speakers' confidence.
- Speakers' shape and rigidity judgments against the design (all six objects were designed to be rigid).
- The model's perception answers (shape, rigidity, count).
- Wording checks.

**Exploratory**
Does classifier choice follow the respondent's own rigidity judgment?
- For speakers: a cross-table of rigidity judgment x preferred classifier, over all objects and over the long objects.
- For the model: its perceived rigidity next to its photo choice.

**What is not done**
- No hypothesis tests or p-values.
- No exclusion of speakers or objects beyond 7.1.
- No claims beyond these six objects, this model and these three speakers.

## 7. Deviations and decisions (as frozen before the v2 run)

1. **A speaker was replaced.** One speaker who completed the sheet as ZH2 grew up in mainland China, which is outside the study population (speakers who grew up in Taiwan). That speaker was excluded before the v2 run, after their answers had been seen. A replacement who grew up in Taiwan completed List 2 under the same code.
   - The replacement gave the same preferred classifier as the excluded speaker on all six objects, so the majority reference is unchanged.
   - Rigidity judgments, confidence, alternatives and wording checks differ between the two speakers.
   - The excluded sheet is neither analysed nor published.
2. **Japanese not run.** The Japanese sessions did not take place, so v2 is Mandarin only (`--langs zh-TW`). The poster run also scored Japanese model-only; those rows are not analysed.
3. **Noun screening.** The made-up nouns were screened in person with one speaker who did not complete a scored sheet; `noun_screening.xlsx` was not used. That screening narrowed five candidates to 諾巴 and 普奈. The model-side screen (`screen_nouns.py`) is expected among the poster-run outputs *(to be confirmed)*.
   - *Clarified after the v2 run:* the poster-run outputs were not recovered, so no model-side noun screen is on record.
4. **The poster run was not pinned.** v1 installed the latest transformers (5.26.0 at the time) and did not record the model revision. v2 pins both. Code v4.2 adds logging only: fingerprints, resolved commit and library versions.
5. **The candidate set grows with the speakers.** It is the 14 listed classifiers plus every classifier a speaker wrote; v2 adds 坨 and 粒. The poster run's list, built from one speaker, is in its `run_log.json`. Adding a candidate changes every probability, but it changes a choice only where the new candidate wins.
   - *Clarified after the v2 run:* strictly, this holds within one noun. The reported choice averages two nouns, so a new candidate could in principle change it. Checked on the v2 scores: removing 坨, or both 坨 and 粒, changes no choice in any condition.
6. **Wording unchanged.** ZH1 judged the model instruction unnatural and left the naturalness of the tile description blank. ZH2 and ZH3 judged every text natural. The wording stays the same in v2 so that v1 and v2 remain comparable; a revision is listed for the next version.
7. **Low confidence.** ZH3 gave confidence 1 (unsure) on all six objects. No exclusion; reported.
8. **Lists.** As planned: ZH1 List 1, ZH2 List 2, ZH3 List 1. With three speakers the lists are unbalanced (2:1).

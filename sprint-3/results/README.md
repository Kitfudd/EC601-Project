# Sprint 3 (record only)

Run in Sprint 3 on Colab (L4 GPU), bfloat16, torch 2.14.1, transformers 5.26.0 installed unpinned, model revision not recorded. The reference was one speaker (ZH1).

These files transcribe the results sheets from the initial test run.
- `v1_record.csv`: the model's choice per object in each input condition (both nouns averaged), and the image effect E against a grey image for ZH1's classifier (rounded to 2 decimals on the sheet).
- `v1_record_counts.csv`: the counts the sheets reported against ZH1.

`code/compare_v1.py` compares these with the sprint 4 run.

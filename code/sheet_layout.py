"""Contains shared definitions, such as the pilot stimuli, prompts, candidates, made-up nouns, and the answer-sheet layout.

Edit here, then regenerate items and sheets:
    python make_items.py --tests A --zh N1,N2 --ja N1,N2 --out items_A.csv
    python make_answer_sheet.py --zh N1,N2 --ja N1,N2 --images images/ --contact you@school.edu
"""

LANGS = ["zh-TW", "ja"]

# Counting sentence, where ＿ marks the classifier slot.
SENTENCE = {
    "zh-TW": "桌上有三＿{noun}。",
    "ja": "机の上に{noun}が三＿あります。",
}

# Candidate classifiers for the model
# Speakers type freely (no list is shown to them) and answers are added to the model's candidates automatically
CANDIDATES = {
    "zh-TW": ["個", "條", "根", "張", "片", "塊", "顆", "團", "支", "隻", "捲", "卷", "捆", "束"],
    "ja": ["個", "つ", "本", "枚", "匹", "切れ", "粒", "塊", "玉", "巻", "束"],
}
DEFAULT_CLASSIFIER = {"zh-TW": {"個"}, "ja": {"個", "つ"}}

# Made-up noun candidates:
#  zh-TW: dropped 達莫 (≈ 達摩), 柯伊 and 蘇倫 (surname / personal-name look); 彼諾 kept as borderline
#  ja: dropped ダクス (≈ ダックス, dachshund) and トゥーマ (name-like, rare mora)
NONCE_CANDIDATES = {
    "zh-TW": ["普古", "諾巴", "巴可", "普奈", "彼諾"],
    "ja": ["ネモラ", "ピラセ", "トナペ", "セノパ", "レヌカ"],
}
# Model should return usual classifier for each of the below real noun controls for screening
SCREEN_CONTROLS = {"zh-TW": {"鉛筆": "支", "紙": "張"}, "ja": {"鉛筆": "本", "紙": "枚"}}

# Real nouns for Test C
NOUNS = {
    "zh-TW": {"paper": "紙", "cucumber": "小黃瓜", "string": "繩子"},
    "ja": {"paper": "紙", "cucumber": "きゅうり", "string": "ひも"},
}

# Written descriptions (no-image condition) with one per item and same pattern for every item
# (outline + shape + rigid), no size words, no nouns that carry their own classifier
DESCRIPTIONS = {
    "zh-TW": {
        "rod": "細長、圓柱形、硬的東西", "taper": "細長、一頭粗一頭細、硬的東西",
        "disc": "扁平、圓形、硬的東西", "tile": "扁平、正方形、硬的東西",
        "ball": "圓球形、硬的東西", "cube": "正方體、硬的東西",
        "paper_sheet": "平平的紙", "paper_wad": "揉成球狀的紙",
        "cuc_whole": "完整的小黃瓜", "cuc_slice": "切成薄薄圓形的小黃瓜",
        "string_straight": "拉直的繩子", "string_coil": "捲起來的繩子",
    },
    "ja": {
        "rod": "細長い円柱形の硬いもの", "taper": "細長く、片方の端が細くなっている硬いもの",
        "disc": "平たい円形の硬いもの", "tile": "平たい正方形の硬いもの",
        "ball": "球形の硬いもの", "cube": "立方体の硬いもの",
        "paper_sheet": "平らな紙", "paper_wad": "丸めた紙",
        "cuc_whole": "丸ごとのきゅうり", "cuc_slice": "薄い輪切りにしたきゅうり",
        "string_straight": "まっすぐに伸ばしたひも", "string_coil": "巻いたひも",
    },
}

# Test A (stimuli) rendered images in a consistent clay colour
# code = blind participant-facing ID (A01-A06)
ITEMS = [
    {"item_id": "A_long_1", "code": "A02", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "straight rod", "shape_class": "long", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "rod"},
    {"item_id": "A_long_2", "code": "A06", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "tapered rod", "shape_class": "long", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "taper"},
    {"item_id": "A_flat_1", "code": "A04", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "round disc", "shape_class": "flat", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "disc"},
    {"item_id": "A_flat_2", "code": "A01", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "square tile", "shape_class": "flat", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "tile"},
    {"item_id": "A_comp_1", "code": "A05", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "ball", "shape_class": "compact", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "ball"},
    {"item_id": "A_comp_2", "code": "A03", "test": "A", "pair_id": "", "material": "rendered clay colour",
     "form": "cube", "shape_class": "compact", "rigidity": "rigid", "cl_type": "sortal", "desc_key": "cube"},
    {"item_id": "C_paper_sheet", "code": "C01", "test": "C", "pair_id": "paper", "material": "paper",
     "form": "flat sheet", "shape_class": "flat", "rigidity": "flexible", "cl_type": "sortal",
     "desc_key": "paper_sheet", "noun_key": "paper"},
    {"item_id": "C_paper_wad", "code": "C02", "test": "C", "pair_id": "paper", "material": "paper",
     "form": "crumpled wad", "shape_class": "compact", "rigidity": "", "cl_type": "measure",
     "desc_key": "paper_wad", "noun_key": "paper"},
    {"item_id": "C_cuc_whole", "code": "C03", "test": "C", "pair_id": "cucumber", "material": "cucumber",
     "form": "whole", "shape_class": "long", "rigidity": "rigid", "cl_type": "sortal",
     "desc_key": "cuc_whole", "noun_key": "cucumber"},
    {"item_id": "C_cuc_slice", "code": "C04", "test": "C", "pair_id": "cucumber", "material": "cucumber",
     "form": "round slice", "shape_class": "flat", "rigidity": "", "cl_type": "measure",
     "desc_key": "cuc_slice", "noun_key": "cucumber"},
    {"item_id": "C_string_straight", "code": "C05", "test": "C", "pair_id": "string", "material": "string",
     "form": "straight length", "shape_class": "long", "rigidity": "flexible", "cl_type": "sortal",
     "desc_key": "string_straight", "noun_key": "string"},
    {"item_id": "C_string_coil", "code": "C06", "test": "C", "pair_id": "string", "material": "string",
     "form": "coil", "shape_class": "compact", "rigidity": "flexible", "cl_type": "measure",
     "desc_key": "string_coil", "noun_key": "string"},
]
CODE_TO_ITEM = {it["code"]: it["item_id"] for it in ITEMS}

# Test A presentation order
ORDER_A = ["A01", "A02", "A03", "A04", "A05", "A06"]
# Made-up noun per Test A item: each noun once per shape class, and List 2 swaps the nouns.
NOUN_INDEX_LIST1 = {"A_long_1": 0, "A_long_2": 1, "A_flat_1": 0, "A_flat_2": 1, "A_comp_1": 0, "A_comp_2": 1}


def noun_index(item_id, list_no):
    i = NOUN_INDEX_LIST1[item_id]
    return i if int(list_no)     == 1 else 1 - i


# ================================================================== 
# Answer sheet layout (shared by the sheet builder and the pilot script's reader)
# ==================================================================
SPEAKER_ROWS = {"Speaker ID": 3, "Region": 4, "Reads": 5, "Consent take part": 6, "Consent public": 7}
LIST_CELL = "C8"
NOUN_CELLS = ("C9", "D9")
HEADER_ROW = 11
FIRST_ITEM_ROW = 13  # row 12 is a format hint, not an answer
COLUMNS = [
    ("code", 10),
    ("picture", 38),
    ("sentence", 30),
    ("preferred", 18),
    ("acceptable", 24),
    ("confidence", 14),
    ("shape", 26),
    ("rigidity", 18),
    ("comment", 28),
]

#!/usr/bin/env python3
"""Build the Test A speaker answer sheets (List 1 and List 2) with the made-up nouns frozen in, plus a short noun-screening form for non-scored consultants.

    python make_answer_sheet.py --zh 普古,諾巴 --ja ネモラ,ピラセ --images images/ --contact you@school.edu
    python make_answer_sheet.py --screening-form      # noun_screening.xlsx

List 1 and List 2 differ only in which noun goes with which picture (each noun once per shape class)
and in item order (List 2 is reversed). The list used alternates between speakers, i.e. ZH1 List 1, ZH2 List 2, ...
"""
import argparse
import tempfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from PIL import Image

from sheet_layout import (COLUMNS, DESCRIPTIONS, FIRST_ITEM_ROW, HEADER_ROW, ITEMS, LANGS, LIST_CELL,
                          NONCE_CANDIDATES, NOUN_CELLS, ORDER_A, SENTENCE, SPEAKER_ROWS, noun_index)

FONT = "Arial"
REQ = PatternFill("solid", fgColor="FFE699")    # required answer cells
OPT = PatternFill("solid", fgColor="FFF8E1")    # optional answer cells
GREY = PatternFill("solid", fgColor="EDEDED")
HEAD = PatternFill("solid", fgColor="1E2A38")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
PROMPT = {"zh-TW": "請在空格填入最合適的量詞，只回答完整的句子：",
          "ja": "空欄に最も適切な助数詞を入れて、完成した文だけを答えてください："}

T = {
    "zh-TW": {
        "title": "量詞研究（試驗 A）回答表 · Classifier study (Test A) answer sheet",
        "intro": [
            "請獨自完成，不要和別人討論，也不要看任何模型的回答。 Work alone; do not discuss answers or look at model output.",
            "每張圖片裡有三個相同的物體放在桌上。請用您最自然會說的量詞完成句子。 Each picture shows three identical objects on a table; complete the sentence with the classifier you would naturally use.",
            "句子裡的名詞是虛構的詞，沒有特別意思；請把它當作圖片中物體的名稱。 The noun is made up; treat it as the name of the pictured objects.",
            "最自然的量詞：只填一個。 其他也可以接受的量詞（選填）：用「、」分隔，沒有就留白。 Preferred: one classifier. Other acceptable (optional): separate with 、 or leave blank.",
            "把握程度是針對您填的最自然量詞：1＝不確定，2＝大致確定，3＝非常確定。 Confidence refers to your preferred classifier: 1 unsure, 2 fairly sure, 3 certain.",
            "形狀、軟硬：依照您看到的圖片選擇；不符合時選「其他」或「不確定」。 Shape, rigidity: as the picture looks to you; choose other or unclear if none fits.",
            "深黃色格子必填，淺黃色格子選填。最後請完成表格下方的檢查。您可以隨時停止。 Dark yellow = required, light yellow = optional. Then complete the checks below the table. You may stop at any time.",
        ],
        "meta": {"Speaker ID": "代碼 Speaker ID（研究者提供）", "Region": "成長地區／口音 Region or variety（例：台北、台中、高雄）",
                 "Reads": "平常閱讀 Usually read", "Consent take part": "同意參與 Consent to take part (Y/N)",
                 "Consent public": "同意公開 Consent to public record (Y/N)"},
        "reads_opts": ["繁體 Traditional", "簡體 Simplified", "兩者 Both"],
        "consent_take_part": "我同意參與這項課堂研究，並同意我的匿名回答用於研究結果（海報、報告）。 I agree to take part and for my anonymised answers to be used in the results (poster, report).",
        "consent_public": "我同意我的匿名個別回答放在公開資料紀錄（GitHub）。 I agree that my anonymised individual answers may be posted in the public data record (GitHub).",
        "withdraw": "如要撤回，請聯絡 {contact}。已印在海報上的彙總結果無法更改；公開資料紀錄中的回答可隨時刪除。 To withdraw, contact {contact}. Summaries already printed on the poster cannot be changed; answers in the public record can be removed at any time.",
        "list": "版本 List", "nouns": "虛構名詞 Made-up nouns",
        "head": ["代碼 Code", "圖片 Picture", "句子 Sentence", "最自然的量詞 Preferred classifier",
                 "其他可接受（選填）Other acceptable (optional)", "把握程度 Confidence 1–3",
                 "形狀 Shape", "軟硬 Rigidity", "備註（選填）Comment (optional)"],
        "hint": ["格式", "", "", "只填一個 one", "用「、」分隔 separate with 、", "1 / 2 / 3", "選一項 choose", "選一項 choose", ""],
        "shape_opts": ["long 細長", "flat 扁平", "compact 立體（不細長也不扁平）", "other 其他", "unclear 不確定"],
        "rigid_opts": ["rigid 硬", "flexible 軟", "unclear 不確定"],
        "check_title": "檢查 Checks：請判斷下列句子與描述 Judge each sentence and description",
        "check_head": ["內容 Text", "自然嗎？Natural? (Y/N)", "含有量詞嗎？Contains a classifier? (Y/N)", "更好的說法（選填）Better wording (optional)"],
        "frame_label": "句型 Sentence frame", "prompt_label": "給模型的指示 Instruction given to the model",
        "desc_label": "描述 Description",
    },
    "ja": {
        "title": "助数詞の研究（テスト A）回答表 · Classifier study (Test A) answer sheet",
        "intro": [
            "一人で記入してください。他の人と相談したり、モデルの回答を見たりしないでください。 Work alone; do not discuss answers or look at model output.",
            "各画像には、同じ物が三つ机の上に置かれています。最も自然だと思う助数詞で文を完成させてください。 Each picture shows three identical objects on a table; complete the sentence with the classifier you would naturally use.",
            "文中の名詞は作られた言葉で、特に意味はありません。画像の物の名前だと考えてください。 The noun is made up; treat it as the name of the pictured objects.",
            "最も自然な助数詞：一つだけ記入。他に使える助数詞（任意）：「、」で区切り、なければ空欄。 Preferred: one classifier. Other acceptable (optional): separate with 、 or leave blank.",
            "確信度は記入した最も自然な助数詞についてです：1＝自信がない、2＝だいたい自信がある、3＝とても自信がある。 Confidence refers to your preferred classifier: 1 unsure, 2 fairly sure, 3 certain.",
            "形・硬さ：画像を見た印象で選んでください。当てはまらない場合は「その他」か「わからない」。 Shape, rigidity: as the picture looks to you; choose other or unclear if none fits.",
            "濃い黄色は必須、薄い黄色は任意です。最後に表の下の確認をお願いします。いつでも中止できます。 Dark yellow = required, light yellow = optional. Then complete the checks below the table. You may stop at any time.",
        ],
        "meta": {"Speaker ID": "ID Speaker ID（研究者が記入）", "Region": "出身地域・方言 Region or variety（例：東京、大阪、福岡）",
                 "Reads": "", "Consent take part": "参加への同意 Consent to take part (Y/N)",
                 "Consent public": "公開への同意 Consent to public record (Y/N)"},
        "reads_opts": [],
        "consent_take_part": "この授業の研究に参加し、匿名化された回答が研究結果（ポスター、レポート）に使われることに同意します。 I agree to take part and for my anonymised answers to be used in the results (poster, report).",
        "consent_public": "匿名化された個々の回答が公開データ記録（GitHub）に掲載されることに同意します。 I agree that my anonymised individual answers may be posted in the public data record (GitHub).",
        "withdraw": "撤回を希望する場合は {contact} までご連絡ください。印刷済みのポスターの集計結果は変更できませんが、公開データ記録の回答はいつでも削除できます。 To withdraw, contact {contact}. Summaries already printed on the poster cannot be changed; answers in the public record can be removed at any time.",
        "list": "リスト List", "nouns": "作られた名詞 Made-up nouns",
        "head": ["コード Code", "画像 Picture", "文 Sentence", "最も自然な助数詞 Preferred classifier",
                 "他に使える助数詞（任意）Other acceptable (optional)", "確信度 Confidence 1–3",
                 "形 Shape", "硬さ Rigidity", "コメント（任意）Comment (optional)"],
        "hint": ["記入例", "", "", "一つだけ one", "「、」で区切る separate with 、", "1 / 2 / 3", "一つ選ぶ choose", "一つ選ぶ choose", ""],
        "shape_opts": ["long 細長い", "flat 平たい", "compact 立体的（細長くも平たくもない）", "other その他", "unclear わからない"],
        "rigid_opts": ["rigid 硬い", "flexible 柔らかい", "unclear わからない"],
        "check_title": "確認 Checks：次の文と説明について判断してください Judge each sentence and description",
        "check_head": ["内容 Text", "自然ですか？Natural? (Y/N)", "助数詞を含みますか？Contains a classifier? (Y/N)", "より良い表現（任意）Better wording (optional)"],
        "frame_label": "文型 Sentence frame", "prompt_label": "モデルへの指示 Instruction given to the model",
        "desc_label": "説明 Description",
    },
}


def f(bold=False, italic=False, color="000000", size=10):
    return Font(name=FONT, bold=bold, italic=italic, color=color, size=size)


def dropdown(ws, opts, ref, strict=True):
    dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, showErrorMessage=strict)
    ws.add_data_validation(dv)
    dv.add(ref)


def answer_tab(wb, lang, nouns, list_no, images_dir, contact, tmp):
    t = T[lang]
    ws = wb.create_sheet(lang)
    ws["A1"] = t["title"]
    ws["A1"].font = f(bold=True, size=12)
    ws["A2"] = "→ " + ("說明見 Read me 分頁 Instructions: see the Read me tab" if lang == "zh-TW"
                       else "説明は Read me タブ Instructions: see the Read me tab")
    ws["A2"].font = f(italic=True, color="595959")
    for key, r in SPEAKER_ROWS.items():
        label = t["meta"][key]
        if not label:
            continue
        ws.cell(row=r, column=1, value=label).font = f(bold=True)
        c = ws.cell(row=r, column=3)
        c.fill, c.border = REQ, BOX
    dropdown(ws, ["Y", "N"], "C6:C7")
    if t["reads_opts"]:
        dropdown(ws, t["reads_opts"], "C5")
    ws.cell(row=6, column=4, value=t["consent_take_part"]).font = f(italic=True)
    ws.cell(row=7, column=4, value=t["consent_public"]).font = f(italic=True)
    ws.cell(row=8, column=4, value=t["withdraw"].format(contact=contact)).font = f(italic=True, color="595959")
    for r in range(3, 10):
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        ws.cell(row=r, column=1).alignment = Alignment(wrap_text=True, vertical="center")
        if r in (6, 7, 8):
            ws.merge_cells(start_row=r, start_column=4, end_row=r, end_column=9)
            ws.cell(row=r, column=4).alignment = Alignment(wrap_text=True, vertical="center")
            ws.row_dimensions[r].height = 42
        else:
            ws.row_dimensions[r].height = 22
    ws.cell(row=8, column=1, value=t["list"]).font = f(bold=True)
    ws[LIST_CELL] = list_no
    ws.cell(row=9, column=1, value=t["nouns"]).font = f(bold=True)
    ws[NOUN_CELLS[0]], ws[NOUN_CELLS[1]] = nouns
    for ref in (LIST_CELL, *NOUN_CELLS):
        ws[ref].fill, ws[ref].font = GREY, f(color="404040", size=12)

    for j, ((key, width), title) in enumerate(zip(COLUMNS, t["head"]), 1):
        c = ws.cell(row=HEADER_ROW, column=j, value=title)
        c.font = f(bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[c.column_letter].width = width
    ws.row_dimensions[HEADER_ROW].height = 44
    for j, text in enumerate(t["hint"], 1):
        c = ws.cell(row=HEADER_ROW + 1, column=j, value=text or None)
        c.font, c.fill, c.border = f(italic=True, color="595959"), GREY, BOX

    order = ORDER_A if int(list_no) == 1 else list(reversed(ORDER_A))
    by_code = {it["code"]: it for it in ITEMS}
    for i, code in enumerate(order):
        it = by_code[code]
        r = FIRST_ITEM_ROW + i
        noun = nouns[noun_index(it["item_id"], list_no)]
        vals = {"code": code, "picture": None, "sentence": SENTENCE[lang].format(noun=noun)}
        for j, (key, _) in enumerate(COLUMNS, 1):
            c = ws.cell(row=r, column=j, value=vals.get(key))
            c.font = f(size=12 if key in ("sentence", "preferred", "acceptable") else 10)
            c.border = BOX
            c.alignment = Alignment(vertical="center", wrap_text=True)
            if key not in vals:
                c.fill = OPT if key in ("acceptable", "comment") else REQ
        src = Path(images_dir) / f"{it['item_id']}.jpg"
        if not src.exists():
            raise SystemExit(f"Missing image for {code}: {src}")
        thumb = tmp / f"{lang}_{code}_{list_no}.png"
        im = Image.open(src).convert("RGB")
        im.thumbnail((260, 195))
        im.save(thumb)
        ws.add_image(XLImage(str(thumb)), f"B{r}")
        ws.row_dimensions[r].height = 150
    last = FIRST_ITEM_ROW + len(order) - 1
    col = {k: chr(64 + j) for j, (k, _) in enumerate(COLUMNS, 1)}
    dropdown(ws, ["1", "2", "3"], f"{col['confidence']}{FIRST_ITEM_ROW}:{col['confidence']}{last}")
    dropdown(ws, t["shape_opts"], f"{col['shape']}{FIRST_ITEM_ROW}:{col['shape']}{last}")
    dropdown(ws, t["rigid_opts"], f"{col['rigidity']}{FIRST_ITEM_ROW}:{col['rigidity']}{last}")

    # Checks: sentence frame, model instruction, each written description
    r0 = last + 3
    ws.cell(row=r0, column=1, value=t["check_title"]).font = f(bold=True)
    for cidx, text in zip((1, 4, 5, 6), t["check_head"]):
        c = ws.cell(row=r0 + 1, column=cidx, value=text)
        c.font, c.alignment = f(bold=True), Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[r0 + 1].height = 30
    rows = [(t["frame_label"], SENTENCE[lang].format(noun=nouns[0]), False),
            (t["prompt_label"], PROMPT[lang], False)]
    seen = []
    for code in ORDER_A:
        k = by_code[code]["desc_key"]
        if k not in seen:
            seen.append(k)
            rows.append((t["desc_label"], DESCRIPTIONS[lang][k], True))
    for k, (label, text, ask_cl) in enumerate(rows):
        rr = r0 + 2 + k
        ws.cell(row=rr, column=1, value=label).font = f(color="595959")
        ws.cell(row=rr, column=2, value=text).font = f(size=12)
        ws.merge_cells(start_row=rr, start_column=2, end_row=rr, end_column=3)
        for cidx in ((4, 5) if ask_cl else (4,)):
            c = ws.cell(row=rr, column=cidx)
            c.fill, c.border = REQ, BOX
        if not ask_cl:
            ws.cell(row=rr, column=5, value="—").font = f(color="595959")
        ws.merge_cells(start_row=rr, start_column=6, end_row=rr, end_column=9)
        c = ws.cell(row=rr, column=6)
        c.fill, c.border, c.alignment = OPT, BOX, Alignment(wrap_text=True)
    dropdown(ws, ["Y", "N"], f"D{r0 + 2}:E{r0 + 1 + len(rows)}")
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0


def readme_tab(ws, contact):
    ws.title = "Read me"
    lines = [("Classifier study (Test A) · 量詞研究 · 助数詞の研究", True), ("", False)]
    for lang in LANGS:
        lines.append((f"[{lang}]", True))
        lines += [(s, False) for s in T[lang]["intro"]]
        lines.append(("", False))
    lines.append((f"Contact / 聯絡 / 連絡先: {contact}", False))
    for i, (text, bold) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=text)
        c.font = f(bold=bold, size=12 if bold else 10)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 150


def build(out_dir, nouns, images_dir, contact):
    tmp = Path(tempfile.mkdtemp())
    paths = []
    for list_no in (1, 2):
        wb = Workbook()
        readme_tab(wb.active, contact)
        for lang in LANGS:
            answer_tab(wb, lang, nouns[lang], list_no, images_dir, contact, tmp)
        p = Path(out_dir) / f"speaker_sheet_A_list{list_no}.xlsx"
        wb.save(p)
        paths.append(p)
    return paths


def screening_form(path):
    """Short form for 1–2 consultants per language, done before any scored session."""
    q = {"zh-TW": ["唸法（拼音＋聲調）Reading (pinyin + tones)",
                   "像任何詞、名字、品牌、地名或外來語嗎？是哪個？ Resembles any word, name, brand, place or loanword? Which?",
                   "讓您聯想到某種物體、材料、形狀、大小、動物或人嗎？ Suggests an object, material, shape, size, animal or person?",
                   "放進「桌上有三＿○○。」自然嗎？(Y/N) Natural as a countable noun in the frame?",
                   "第一個聯想 First association"],
         "ja": ["読み方 Reading",
                "何かの単語・名前・ブランド・地名・外来語に似ていますか？どれ？ Resembles any word, name, brand, place or loanword? Which?",
                "特定の物・材料・形・大きさ・動物・人を連想させますか？ Suggests an object, material, shape, size, animal or person?",
                "「机の上に○○が三＿あります。」で自然ですか？(Y/N) Natural as a countable noun in the frame?",
                "最初に浮かぶ連想 First association"]}
    wb = Workbook()
    ws0 = wb.active
    ws0.title = "Read me"
    ws0["A1"] = ("Made-up noun screening, before any scored session. Report any association, even a weak one. "
                 "請如實寫下任何聯想，即使很弱。 どんなに弱い連想でも書いてください。")
    ws0["A1"].font = f(bold=True)
    ws0.column_dimensions["A"].width = 150
    for lang in LANGS:
        ws = wb.create_sheet(lang)
        c = ws.cell(row=1, column=1, value="Candidate")
        c.font, c.fill = f(bold=True, color="FFFFFF"), HEAD
        for j, h in enumerate(q[lang], 2):
            c = ws.cell(row=1, column=j, value=h)
            c.font, c.fill, c.alignment = f(bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True)
            ws.column_dimensions[c.column_letter].width = 30
        ws.row_dimensions[1].height = 70
        ws.column_dimensions["A"].width = 14
        for i, n in enumerate(NONCE_CANDIDATES[lang], 2):
            ws.cell(row=i, column=1, value=n).font = f(size=14)
            for j in range(2, 7):
                c = ws.cell(row=i, column=j)
                c.fill, c.border, c.alignment = REQ, BOX, Alignment(wrap_text=True)
            ws.row_dimensions[i].height = 36
    wb.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--zh", help="two frozen Mandarin nouns, comma-separated")
    ap.add_argument("--ja", help="two frozen Japanese nouns, comma-separated")
    ap.add_argument("--images", default="images")
    ap.add_argument("--contact", default="[RESEARCHER EMAIL]")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--screening-form", action="store_true")
    a = ap.parse_args()
    if a.screening_form:
        screening_form(Path(a.out_dir) / "noun_screening.xlsx")
        print("wrote noun_screening.xlsx")
    else:
        if not (a.zh and a.ja):
            ap.error("give the frozen nouns: --zh N1,N2 --ja N1,N2")
        nouns = {"zh-TW": [n.strip() for n in a.zh.split(",")], "ja": [n.strip() for n in a.ja.split(",")]}
        for p in build(a.out_dir, nouns, a.images, a.contact):
            print("wrote", p)

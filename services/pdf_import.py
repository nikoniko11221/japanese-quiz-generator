import re
import unicodedata

from dataclasses import dataclass, field

import pymupdf

from schemas.vocabulary import WordInput


def lines(page):
    # 按栏分组，再按基线合并同一行中分开绘制的文字。
    columns = [[], []]
    for x, y, _, bottom, text, *_ in page.get_text("words"):
        if bottom < page.rect.height * .92:
            columns[int(x >= page.rect.width / 2)].append(((y + bottom)/2, x, text))
    for column in columns:
        row = []
        for y, x, text in sorted(column):
            if row and y - start > 5:
                yield " ".join(t for _, t in sorted(row))
                row = []
            if not row:
                start = y
            row.append((x, text))
        if row:
            yield " ".join(t for _, t in sorted(row))


TONES = "⓪①②③④⑤⑥⑦⑧⑨⑩"
NUMBER = re.compile(r"^\d+(?:[.．、]|\s+)\s*")
SECTION = re.compile(r"^[一二三四五六七八九十]+[、．.](.+)")


@dataclass
class Preview:
    words: dict[str, WordInput] = field(default_factory=dict)
    groups: dict[str, list[str]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    count: int = 0


def parse_entry(body, group):
    parts = re.split(f"([{TONES}]+)", body, maxsplit=1)
    accent = None
    if len(parts) == 3:
        head, marks, meaning = parts
        accent = TONES.index(marks[0])
    elif "）" in body:
        head, meaning = body.split("）", 1)
        head += "）"
    else:
        head, meaning = body.split(maxsplit=1)
    head = head.replace(" ", "")
    word, _, kana = head.partition("（")
    kana = kana.rstrip("）")
    kana = re.sub(r"\d+$", "", kana)
    if re.search("[一-龥]", kana):
        # 原文有「うまい（上手い）」等以假名为词头的条目。
        kana = ""
    if not kana and re.fullmatch("[ぁ-んァ-ヺー]+", word):
        kana = word
    prefix = re.match("[ァ-ヺー]+", word)
    if prefix and kana and not kana.startswith(prefix[0]):
        kana = prefix[0] + kana
    pos = group.split("（")[0]
    meaning = meaning.replace(" ", "")
    if pos == "动词" and (verb := re.match(r"[自他]+[123１２３]", meaning)):
        pos += " · " + unicodedata.normalize("NFKC", verb[0])
        meaning = meaning[verb.end():]
    senses = list(dict.fromkeys(s for s in re.split("[；;]", meaning) if s))
    if not word or not senses:
        raise ValueError
    return WordInput(word, kana, accent, pos, senses)


def parse_pdf(content):
    if not content:
        raise ValueError("PDF 文件为空。")
    result = Preview()
    group = "未分类"
    entries = []
    try:
        with pymupdf.open(stream=content, filetype="pdf") as doc:
            if doc.needs_pass:
                raise ValueError("请先解除 PDF 密码。")
            for page in doc:
                for line in lines(page):
                    if section := SECTION.match(line):
                        group = section[1].strip()
                    elif number := NUMBER.match(line):
                        entries.append([page.number + 1, group, line[number.end():]])
                    elif entries and entries[-1][2][-1:] in TONES:
                        entries[-1][2] += line
                    elif "高考必考及高频词汇" not in line:
                        result.warnings.append(f"第 {page.number+1} 页未识别 · {line}")
    except (RuntimeError, pymupdf.FileDataError) as exc:
        raise ValueError("无法读取 PDF，请检查文件。") from exc
    for page, group, body in entries:
        try:
            item = parse_entry(body, group)
        except ValueError:
            result.warnings.append(f"第 {page} 页未解析 · {body}")
            continue
        result.count += 1
        old = result.words.setdefault(item.word, item)
        if old.kana != item.kana and old.kana and item.kana:
            result.warnings.append(f"第 {page} 页同形异读，保留首次读音，跳过 · {body}")
            continue
        old.meanings = list(dict.fromkeys(old.meanings + item.meanings))
        if old.accent is None:
            old.accent = item.accent
        old.kana = old.kana or item.kana
        groups = result.groups.setdefault(item.word, [])
        if group not in groups:
            groups.append(group)
    if not result.words:
        raise ValueError("未找到带编号的词条，请上传与《素材》同版式的文字 PDF。扫描件需先做 OCR。")
    return result

from io import BytesIO
from pathlib import Path
from threading import Lock

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from services.quiz import KANA, WORD, MEANING

FONT = "QuizCJK"
LOCK = Lock()
WIDTH, HEIGHT = A4


def wrap(text, width, size):
    line = ""
    for char in text:
        if pdfmetrics.stringWidth(line + char, FONT, size) > width:
            yield line
            line = ""
        line += char
    yield line


def export_pdf(quiz, solutions=False):
    # ReportLab 会在字体对象上保存文档子集状态。
    with LOCK:
        if FONT not in pdfmetrics.getRegisteredFontNames():
            fonts = (
                (Path("/System/Library/Fonts/Supplemental/Songti.ttc"), 6),
                (Path("/System/Library/Fonts/STHeiti Light.ttc"), 0),
                (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"), 0),
            )
            for path, subfont in fonts:
                if path.exists():
                    pdfmetrics.registerFont(TTFont(FONT, str(path), subfontIndex=subfont))
                    break
            else:
                raise FileNotFoundError("未找到可用于导出 PDF 的中日韩字体。")
        return _render(quiz, solutions)


def _lines(value, width, size):
    value = value.replace("⋆", "·").replace("・", "·")
    while size > 13 and pdfmetrics.stringWidth(value, FONT, size) > width:
        size -= 1
    return list(wrap(value, width, size)), size


def _accent(canvas, accent, x, y):
    if accent is None:
        return
    canvas.saveState()
    canvas.setStrokeGray(.22)
    canvas.setFillGray(.15)
    canvas.setLineWidth(.85)
    canvas.circle(x, y, 8)
    canvas.setFont("Helvetica", min(11, 20 / len(str(accent))))
    canvas.drawCentredString(x, y - 3.7, str(accent))
    canvas.restoreState()


def _render(quiz, solutions):
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4)
    canvas.setTitle("答案卷" if solutions else "练习卷")
    left, right = 80, 316
    margin = 42
    usable = HEIGHT - 2 * margin
    step = usable / 10
    top = HEIGHT - margin

    for number, q in enumerate(quiz.questions, 1):
        # 两卷先按完整内容计算相同的行高，再决定各位置印文字或留白。
        layout = {
            WORD: _lines(q.word, 182, 20),
            KANA: _lines(q.kana, 182, 14),
            MEANING: _lines("；".join(q.senses), WIDTH - right - 48, 16),
        }
        extra_kana = (len(layout[KANA][0]) - 1) * 19
        extra_main = max((len(layout[WORD][0]) - 1) * 24,
                         (len(layout[MEANING][0]) - 1) * 21)
        height = step + extra_kana + extra_main
        if height > usable:
            raise ValueError(f"第 {number} 题超出单页，请缩短词条后重新生成。")
        if top - height < margin - .01:
            canvas.showPage()
            top = HEIGHT - margin
        base = top - 55 - extra_kana
        canvas.setFont("Times-Roman", 13)
        canvas.setFillGray(.25)
        canvas.drawRightString(62, base + 1, f"{number}.")
        _accent(canvas, q.accent, 282, base + 6)
        canvas.setFillGray(0)
        for name, x, y, leading in (
            (KANA, left, base + 29 + extra_kana, 19),
            (WORD, left, base, 24),
            (MEANING, right, base, 21),
        ):
            if name == KANA and not q.kana:
                continue
            if solutions or q.given == name:
                lines, size = layout[name]
                canvas.setFont(FONT, size)
                for i, line in enumerate(lines):
                    canvas.drawString(x, y - i * leading, line)
        top -= height
    canvas.save()
    return output.getvalue()

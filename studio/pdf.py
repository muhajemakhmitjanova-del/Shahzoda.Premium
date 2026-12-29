import io
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .i18n import tr

FONT_DIR = Path(__file__).resolve().parent / "fonts"
BROWN = colors.HexColor("#4A3528")
GOLD = colors.HexColor("#A88A50")
CREAM = colors.HexColor("#F6F0E5")


def _register():
    if "Sans" in pdfmetrics.getRegisteredFontNames():
        return
    for name, filename in (("Sans", "DejaVuSans.ttf"), ("Sans-Bold", "DejaVuSans-Bold.ttf"),
                           ("Serif", "DejaVuSerif.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / filename)))


def build_pdf(view, lang, photo_name, photo_caption):
    _register()
    base = ParagraphStyle("base", fontName="Sans", fontSize=10, leading=14, textColor=BROWN)
    small = ParagraphStyle("small", parent=base, fontSize=8, leading=11)
    bold = ParagraphStyle("bold", parent=base, fontName="Sans-Bold")
    brand = ParagraphStyle("brand", parent=base, fontName="Serif", fontSize=22, leading=28, textColor=GOLD)
    heading = ParagraphStyle("heading", parent=base, fontName="Serif", fontSize=13, leading=18,
                             spaceBefore=10, spaceAfter=5)
    p = lambda text, style=base: Paragraph(escape(str(text)), style)

    story = [p(view["brand"], brand), p(f"{tr('result_title', lang)} — {tr('date', lang)}: {view['date']}")]

    path = Path(settings.MEDIA_ROOT) / photo_name if photo_name else None
    if path and path.is_file():
        picture = Image(str(path))
        picture._restrictSize(174 * mm, 65 * mm)
        story += [Spacer(1, 4 * mm), picture, p(photo_caption, small)]

    def key_values(title, rows):
        table = Table([[p(k, bold), p(v)] for k, v in rows], colWidths=[62 * mm, 112 * mm])
        table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDD0BB")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return [p(title, heading), table]

    story += key_values(tr("characteristics", lang), view["characteristics"])
    story += key_values(tr("measurements", lang), view["measurements"])

    rows = [[p(tr(k, lang), bold) for k in ("item", "qty", "unit_price", "amount")]]
    rows += [[p(l["label"]), p(l["quantity"]), p(l["price"]), p(l["amount"])] for l in view["lines"]]
    table = Table(rows, colWidths=[70 * mm, 32 * mm, 40 * mm, 32 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), CREAM), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#DDD0BB"))]))
    story += [p(tr("breakdown", lang), heading), table, Spacer(1, 5 * mm),
              p(f"{view['total_label']}: {view['total']}",
                ParagraphStyle("total", parent=bold, fontSize=15, leading=20))]
    if not view["complete"]:
        story.append(p(tr("incomplete", lang), bold))
    story += [Spacer(1, 4 * mm), p(tr("disclaimer", lang), small)]
    if view["phone"]:
        story.append(p(f"{tr('phone', lang)}: {view['phone']}", small))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=14 * mm,
                      bottomMargin=14 * mm, title=f"Shahzoda.Premium — {tr('result_title', lang)}",
                      author="Shahzoda.Premium").build(story)
    return buffer.getvalue()

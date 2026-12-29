"""Turns a stored calculation snapshot into display values and plain text."""
from decimal import Decimal

from django.utils import timezone

from .i18n import tr


def fmt(value):
    """1234567.50 -> "1 234 567,5"."""
    number = Decimal(value)
    text = f"{number:,.2f}".replace(",", " ").replace(".", ",")
    return text.rstrip("0").rstrip(",")


def present(calculation, settings, lang):
    d = calculation.data
    name = lambda obj: obj[lang] if obj else tr("not_specified", lang)
    kgs = tr("kgs", lang)
    decorations = []
    for item in d["decorations"]:
        label = item["name"][lang]
        if item["unit"] == "piece":
            label += f" × {item['pieces']}"
        decorations.append(label)

    characteristics = [(tr("style", lang), name(d["style"])), (tr("fabric", lang), name(d["fabric"])),
                       (tr("color", lang), name(d["color"])),
                       (tr("decorations", lang), ", ".join(decorations) or tr("none", lang))]
    if d["services"]:
        characteristics.append((tr("services", lang), ", ".join(s[lang] for s in d["services"])))
    if d.get("project"):
        characteristics.insert(0, (tr("method_project", lang), d["project"][lang]))
    measurements = [(tr("width", lang), str(d["width"])), (tr("height", lang), str(d["height"])),
                    (tr("windows", lang), str(d["windows"])), (tr("fullness", lang), fmt(d["fullness"])),
                    (tr("consumption", lang), f"{fmt(d['consumption'])} {tr('u_m2', lang)}")]
    lines = []
    for line in d["lines"]:
        missing = line["price"] is None
        lines.append({
            "label": line["label"][lang],
            "quantity": f"{fmt(line['quantity'])} {tr('u_' + line['unit'], lang)}",
            "price": tr("price_missing", lang) if missing else f"{fmt(line['price'])} {kgs}",
            "amount": "—" if missing else f"{fmt(line['amount'])} {kgs}",
        })
    return {
        "brand": "Shahzoda.Premium",
        "date": timezone.localtime(calculation.created_at).strftime("%d.%m.%Y %H:%M"),
        "characteristics": characteristics,
        "measurements": measurements,
        "lines": lines,
        "complete": d["complete"],
        "total_label": tr("total" if d["complete"] else "partial_total", lang),
        "total": f"{fmt(d['total'])} {kgs}",
        "phone": settings.phone,
    }


def as_text(view, lang):
    out = [view["brand"], f"{tr('result_title', lang)} — {view['date']}", "", tr("characteristics", lang) + ":"]
    out += [f"• {k}: {v}" for k, v in view["characteristics"]]
    out += ["", tr("measurements", lang) + ":"]
    out += [f"• {k}: {v}" for k, v in view["measurements"]]
    out += ["", tr("breakdown", lang) + ":"]
    out += [f"• {l['label']} — {l['quantity']} × {l['price']} = {l['amount']}" for l in view["lines"]]
    out += ["", f"{view['total_label']}: {view['total']}"]
    if not view["complete"]:
        out.append(tr("incomplete", lang))
    out += ["", tr("disclaimer", lang)]
    if view["phone"]:
        out.append(f"{tr('phone', lang)}: {view['phone']}")
    return "\n".join(out)

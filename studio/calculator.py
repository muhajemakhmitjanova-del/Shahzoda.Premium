"""Price calculation. All prices and coefficients come from database objects."""
from decimal import ROUND_HALF_UP, Decimal

from .i18n import tr

CENT = Decimal("0.01")


def q2(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money(value):
    return Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _line(kind, label, quantity, unit, price):
    quantity = q2(quantity)
    return {
        "kind": kind,
        "label": label,
        "quantity": str(quantity),
        "unit": unit,
        "price": None if price is None else str(q2(price)),
        "amount": None if price is None else str(money(quantity * price)),
    }


def _labelled(prefix_key, item):
    return {lang: f"{tr(prefix_key, lang)}: {item.loc('name', lang)}" for lang in ("ru", "ky")}


def calculate(*, style, fabric, color, decorations, services, width_cm, height_cm, windows, config):
    """decorations: list of (Decoration, pieces_per_window); services: list of Service."""
    width = Decimal(width_cm) / 100
    height = Decimal(height_cm) / 100
    fullness = style.fullness if style.fullness is not None else config.default_fullness
    cut_width = width * fullness + Decimal(config.side_allowance_cm) / 100
    cut_height = height + Decimal(config.hem_allowance_cm) / 100
    waste = 1 + config.waste_percent / 100
    consumption = q2(cut_width * cut_height * fabric.consumption_coefficient * waste * windows)
    window_area = width * height * windows
    sewing_area = {
        "finished": window_area * fullness,
        "window": window_area,
        "consumption": consumption,
    }[config.sewing_basis]

    lines = [_line("fabric", _labelled("line_fabric", fabric), consumption, "fabric_m2", fabric.price)]
    if color.price:
        lines.append(_line("color", _labelled("line_color", color), consumption, "fabric_m2", color.price))
    lines.append(_line("sewing", _labelled("line_sewing", style), sewing_area, "sewing_m2", style.price))

    def quantity_for(unit, pieces=1):
        return {
            "piece": Decimal(pieces) * windows,
            "window": Decimal(windows),
            "meter": width * windows,
            "m2": window_area,
            "order": Decimal(1),
        }[unit]

    for item, pieces in decorations:
        lines.append(_line("decoration", item.both(), quantity_for(item.unit, pieces), item.unit, item.price))
    for item in services:
        lines.append(_line("service", item.both(), quantity_for(item.unit), item.unit, item.price))

    total = sum((Decimal(l["amount"]) for l in lines if l["amount"] is not None), Decimal("0"))
    return {
        "fullness": str(q2(fullness)),
        "consumption": str(consumption),
        "lines": lines,
        "total": str(total),
        "complete": all(l["amount"] is not None for l in lines),
    }

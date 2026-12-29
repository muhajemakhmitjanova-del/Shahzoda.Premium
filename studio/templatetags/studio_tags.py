from django import template

from ..i18n import tr
from ..summary import fmt

register = template.Library()


@register.simple_tag
def t(key, **kwargs):
    return tr(key, **kwargs)


@register.filter
def loc(obj, field):
    return obj.loc(field) if obj else ""


@register.filter
def num(value):
    return "" if value is None else fmt(value)


@register.filter
def unit_label(code):
    return tr(f"unit_{code}")


@register.filter
def get(mapping, key):
    return mapping.get(key, mapping.get(str(key), ""))

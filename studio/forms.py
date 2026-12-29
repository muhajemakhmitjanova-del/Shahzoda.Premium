from decimal import Decimal, InvalidOperation

from django import forms

from .i18n import tr
from .models import Color, CurtainStyle, Decoration, Fabric, Service

LIMITS = {"width": (30, 2000), "height": (30, 600), "windows": (1, 50), "pieces": (1, 50)}


def parse_int(raw, name):
    """Return (value, error). Accepts "150", "150,0"."""
    text = str(raw or "").strip().replace(",", ".").replace(" ", "")
    if not text:
        return None, tr("err_required")
    try:
        number = Decimal(text)
        if not number.is_finite():
            raise InvalidOperation
    except InvalidOperation:
        return None, tr("err_number")
    low, high = LIMITS[name]
    if not low <= number <= high:
        return None, tr("err_range", min=low, max=high)
    if number != number.to_integral_value():
        return None, tr("err_int")
    return int(number), None


class CalculatorForm(forms.Form):
    """Validation with messages in the visitor's language."""
    CHOICES = {"style": CurtainStyle, "fabric": Fabric, "color": Color}

    def clean(self):
        cleaned = {}
        for name, model in self.CHOICES.items():
            raw = str(self.data.get(name, "")).strip()
            if not raw:
                self.add_error(None, forms.ValidationError(tr("err_required"), code=name))
                continue
            item = model.objects.filter(pk=raw, is_active=True).first() if raw.isdigit() and len(raw) < 12 else None
            if item is None:
                self.add_error(None, forms.ValidationError(tr("err_choice"), code=name))
            cleaned[name] = item
        for name in ("width", "height", "windows"):
            value, error = parse_int(self.data.get(name), name)
            if error:
                self.add_error(None, forms.ValidationError(error, code=name))
            cleaned[name] = value

        decorations = []
        chosen = self._ids("decorations")
        found = {str(d.pk): d for d in Decoration.objects.filter(pk__in=chosen, is_active=True)}
        if len(found) != len(chosen):
            self.add_error(None, forms.ValidationError(tr("err_choice"), code="decorations"))
        for pk, item in found.items():
            pieces = 1
            if item.unit == "piece":
                pieces, error = parse_int(self.data.get(f"qty_{pk}", "1") or "1", "pieces")
                if error:
                    self.add_error(None, forms.ValidationError(f"{item.loc('name')}: {error}", code="decorations"))
                    continue
            decorations.append((item, pieces))
        cleaned["decorations"] = sorted(decorations, key=lambda pair: (pair[0].order, pair[0].pk))

        chosen = self._ids("services")
        services = list(Service.objects.filter(pk__in=chosen, is_active=True))
        if len(services) != len(chosen):
            self.add_error(None, forms.ValidationError(tr("err_choice"), code="services"))
        cleaned["services"] = services
        return cleaned

    def _ids(self, name):
        values = self.data.getlist(name) if hasattr(self.data, "getlist") else self.data.get(name, [])
        return {v for v in values if v.isascii() and v.isdigit() and len(v) < 12}

    def field_errors(self):
        result = {}
        for error in self.non_field_errors().as_data():
            result.setdefault(error.code, error.messages[0])
        return result

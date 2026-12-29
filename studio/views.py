from urllib.parse import quote

from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache

from .calculator import calculate
from .forms import CalculatorForm
from .i18n import current_lang, tr
from .models import (Calculation, CalculationSettings, Color, CurtainStyle, Decoration, Fabric, Project,
                     Service, SiteSettings)
from .pdf import build_pdf
from .summary import as_text, present

CATEGORIES = {"styles": (CurtainStyle, "style"), "fabrics": (Fabric, "fabric"),
              "colors": (Color, "color"), "decorations": (Decoration, "decoration")}


def active(model):
    return model.objects.filter(is_active=True)


def projects():
    return (active(Project).select_related("style", "fabric", "color")
            .prefetch_related("photos", "decorations"))


def home(request):
    featured = list(projects().filter(is_featured=True)[:3]) or list(projects()[:3])
    preview = [(key, item) for key, (model, _) in CATEGORIES.items() if (item := active(model).first())]
    return render(request, "home.html", {"featured": featured, "preview": preview})


def catalog(request, category="styles"):
    if category not in CATEGORIES:
        raise Http404
    model, param = CATEGORIES[category]
    return render(request, "catalog.html", {"items": active(model), "category": category,
                                            "param": param, "categories": list(CATEGORIES)})


def works(request):
    return render(request, "works.html", {"projects": projects()})


def project_detail(request, pk):
    return render(request, "project.html", {"project": get_object_or_404(projects(), pk=pk)})


def contacts(request):
    return render(request, "contacts.html")


def _digits(value):
    return value if value and value.isascii() and value.isdigit() and len(value) < 12 else None


def _initial_from_query(request):
    """Pre-fill the calculator from ?project= / ?style= / ?fabric= / ?color= / ?decoration=."""
    initial = {"windows": "1", "decorations": [], "services": [], "qty": {}}
    project = None
    missing = []
    if pk := _digits(request.GET.get("project")):
        project = projects().filter(pk=pk).first()
    if project:
        for field, label in (("style", "style"), ("fabric", "fabric"), ("color", "color")):
            item = getattr(project, field)
            if item and item.is_active:
                initial[field] = str(item.pk)
            else:
                missing.append(tr(label))
        initial["decorations"] = [str(d.pk) for d in project.decorations.all() if d.is_active]
        for field, name in (("width_cm", "width"), ("height_cm", "height")):
            if value := getattr(project, field):
                initial[name] = str(value)
            elif tr("measurements") not in missing:
                missing.append(tr("measurements"))
        if project.windows:
            initial["windows"] = str(project.windows)
    for name in ("style", "fabric", "color"):
        if pk := _digits(request.GET.get(name)):
            initial[name] = pk
    if pk := _digits(request.GET.get("decoration")):
        initial["decorations"] = [pk]
    return initial, project, missing


@never_cache
def calculator_view(request):
    errors = {}
    if request.method == "POST":
        data = request.POST
        values = {name: data.get(name, "") for name in ("style", "fabric", "color", "width", "height", "windows")}
        values["decorations"] = data.getlist("decorations")
        values["services"] = data.getlist("services")
        values["qty"] = {k[4:]: v for k, v in data.items() if k.startswith("qty_")}
        pk = _digits(data.get("project"))
        project = projects().filter(pk=pk).first() if pk else None
        missing = []
        form = CalculatorForm(data)
        if form.is_valid():
            calc = _store(form.cleaned_data, project)
            return redirect("result", pk=calc.pk)
        errors = form.field_errors()
    else:
        values, project, missing = _initial_from_query(request)

    method = "project" if project or request.GET.get("method") == "project" else "custom"
    styles, fabrics, color_list = active(CurtainStyle), active(Fabric), active(Color)
    return render(request, "calculator.html", {
        "styles": styles, "fabrics": fabrics, "colors": color_list,
        "decorations": active(Decoration), "services": active(Service),
        "available": styles.exists() and fabrics.exists() and color_list.exists(),
        "values": values, "errors": errors, "project": project, "method": method,
        "missing": ", ".join(missing), "projects": projects() if method == "project" else [],
    })


def _store(data, project):
    result = calculate(style=data["style"], fabric=data["fabric"], color=data["color"],
                       decorations=data["decorations"], services=data["services"],
                       width_cm=data["width"], height_cm=data["height"], windows=data["windows"],
                       config=CalculationSettings.load())
    photo, source = "", ""
    if project and project.cover:
        photo, source = project.cover.name, "project"
    else:
        for item in (data["style"], data["fabric"], data["color"]):
            if item.image:
                photo, source = item.image.name, "catalog"
                break
    result.update({
        "style": data["style"].both(), "fabric": data["fabric"].both(), "color": data["color"].both(),
        "decorations": [{"name": d.both(), "unit": d.unit, "pieces": n} for d, n in data["decorations"]],
        "services": [s.both() for s in data["services"]],
        "width": data["width"], "height": data["height"], "windows": data["windows"],
        "project": project.both() if project else None,
        "photo": photo, "photo_source": source,
    })
    return Calculation.objects.create(data=result)


def _result_context(request, pk):
    calc = get_object_or_404(Calculation, pk=pk)
    lang = current_lang()
    company = SiteSettings.load()
    view = present(calc, company, lang)
    source = calc.data.get("photo_source")
    caption = tr(f"photo_{source}") if source else ""
    return calc, company, view, as_text(view, lang), caption


@never_cache
def result(request, pk):
    calc, company, view, text, caption = _result_context(request, pk)
    link = request.build_absolute_uri()
    photo = calc.data.get("photo")
    from django.core.files.storage import default_storage
    return render(request, "result.html", {
        "calc": calc, "view": view, "text": text, "caption": caption,
        "photo_url": default_storage.url(photo) if photo and default_storage.exists(photo) else "",
        "share_whatsapp": "https://wa.me/?text=" + quote(text),
        "share_telegram": f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(text, safe='')}",
        "send_whatsapp": (f"https://wa.me/{company.whatsapp_digits}?text={quote(text)}"
                          if company.whatsapp_digits else ""),
    })


def result_pdf(request, pk):
    calc, _, view, _, caption = _result_context(request, pk)
    content = build_pdf(view, current_lang(), calc.data.get("photo"), caption)
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Shahzoda-Premium-{str(calc.pk)[:8]}.pdf"'
    return response


def csrf_failure(request, reason=""):
    return HttpResponseForbidden(render_to_string("403_csrf.html", request=request))

from django import forms
from django.contrib import admin
from django.db import models as db_models
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html

from .i18n import L, current_lang, tr
from .images import validate_photo
from .models import (Calculation, CalculationSettings, Color, CurtainStyle, Decoration, Fabric, Project,
                     ProjectPhoto, Service, SiteSettings)
from .summary import as_text, present

admin.site.site_header = "Shahzoda.Premium"
admin.site.site_title = "Shahzoda.Premium"
admin.site.index_title = L("Панель управления", "Башкаруу панели")


def thumbnail(image, size=56):
    if not image:
        return "—"
    return format_html('<img src="{}" alt="" style="width:{}px;height:{}px;object-fit:cover;border-radius:4px">',
                       image.url, size, size)


class CatalogAdmin(admin.ModelAdmin):
    list_display = ["preview", "name_ru", "name_ky", "price", "order", "is_active"]
    list_display_links = ["preview", "name_ru"]
    list_editable = ["price", "order", "is_active"]
    search_fields = ["name_ru", "name_ky"]
    readonly_fields = ["preview_large"]

    @admin.display(description=L("Фото", "Сүрөт"))
    def preview(self, obj):
        return thumbnail(obj.image)

    @admin.display(description=L("Текущее фото", "Учурдагы сүрөт"))
    def preview_large(self, obj):
        return thumbnail(obj.image, 180)


class ColorWidgetForm(forms.ModelForm):
    class Meta:
        model = Color
        fields = "__all__"
        widgets = {"hex_code": forms.TextInput(attrs={"type": "color"})}


@admin.register(CurtainStyle)
class StyleAdmin(CatalogAdmin):
    list_display = ["preview", "name_ru", "name_ky", "price", "fullness", "order", "is_active"]


@admin.register(Fabric)
class FabricAdmin(CatalogAdmin):
    list_display = ["preview", "name_ru", "name_ky", "price", "consumption_coefficient", "order", "is_active"]
    list_editable = ["price", "consumption_coefficient", "order", "is_active"]


@admin.register(Color)
class ColorAdmin(CatalogAdmin):
    form = ColorWidgetForm


@admin.register(Decoration, Service)
class UnitAdmin(CatalogAdmin):
    list_display = ["preview", "name_ru", "name_ky", "price", "unit", "order", "is_active"]


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultiplePhotoField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data] if data else []
        cleaned = [super(MultiplePhotoField, self).clean(f, initial) for f in files]
        for f in cleaned:
            validate_photo(f)
        return cleaned


class ProjectForm(forms.ModelForm):
    new_photos = MultiplePhotoField(
        required=False, label=L("Добавить фотографии (можно несколько)", "Сүрөт кошуу (бир нечесин тандаса болот)"))

    class Meta:
        model = Project
        fields = "__all__"


class PhotoInline(admin.TabularInline):
    model = ProjectPhoto
    extra = 0
    fields = ["preview", "image", "order"]
    readonly_fields = ["preview"]
    ordering = ["order", "id"]
    formfield_overrides = {db_models.ImageField: {"widget": forms.FileInput}}

    @admin.display(description=L("Просмотр", "Көрүү"))
    def preview(self, obj):
        return thumbnail(obj.image, 90)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    form = ProjectForm
    inlines = [PhotoInline]
    list_display = ["preview", "name_ru", "name_ky", "is_featured", "is_demo", "is_active", "order"]
    list_display_links = ["preview", "name_ru"]
    list_editable = ["is_featured", "is_active", "order"]
    filter_horizontal = ["decorations"]
    search_fields = ["name_ru", "name_ky"]

    class Media:
        js = ["js/admin_photos.js"]

    @admin.display(description=L("Фото", "Сүрөт"))
    def preview(self, obj):
        return thumbnail(obj.cover)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        project = form.instance
        last = project.photos.aggregate(last=db_models.Max("order"))["last"] or 0
        for offset, upload in enumerate(form.cleaned_data.get("new_photos") or [], start=1):
            upload.seek(0)
            ProjectPhoto.objects.create(project=project, image=upload, order=last + offset)


class SingletonAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = self.model.load()
        name = f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change"
        return redirect(reverse(name, args=[obj.pk]))


admin.site.register(SiteSettings, SingletonAdmin)
admin.site.register(CalculationSettings, SingletonAdmin)


@admin.register(Calculation)
class CalculationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "total", "complete", "open_link"]
    fields = ["created_at", "text"]
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description=L("Сумма, сом", "Суммасы, сом"))
    def total(self, obj):
        return obj.data.get("total")

    @admin.display(description=L("Полный", "Толук"), boolean=True)
    def complete(self, obj):
        return obj.data.get("complete")

    @admin.display(description=L("Страница", "Барак"))
    def open_link(self, obj):
        return format_html('<a href="{}" target="_blank">{}</a>', reverse("result", args=[obj.pk]),
                           tr("details"))

    @admin.display(description=L("Расчёт", "Эсеп"))
    def text(self, obj):
        lang = current_lang()
        return format_html('<pre style="white-space:pre-wrap">{}</pre>',
                           as_text(present(obj, SiteSettings.load(), lang), lang))

"""Loads clearly labelled DEMONSTRATION data so the site is not empty on first start."""
from decimal import Decimal as D

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from studio.models import (CalculationSettings, Color, CurtainStyle, Decoration, Fabric, Project,
                           ProjectPhoto, Service, SiteSettings)

SEED = settings.BASE_DIR / "seed_assets"


def make(model, image=None, **fields):
    item = model(**fields)
    if image:
        with open(SEED / f"{image}.jpg", "rb") as handle:
            item.image = File(handle, name=f"{image}.jpg")
            item.save()
    else:
        item.save()
    return item


class Command(BaseCommand):
    help = "Load demonstration catalogue and projects (only into an empty database)."

    @transaction.atomic
    def handle(self, *args, **options):
        if any(m.objects.exists() for m in (CurtainStyle, Fabric, Color, Decoration, Service, Project)):
            self.stdout.write("Database already has data - nothing was changed.")
            return
        styles = [make(CurtainStyle, img, order=i, name_ru=ru, name_ky=ky, price=D(price),
                       fullness=D(full) if full else None, description_ru=dru, description_ky=dky)
                  for i, (img, ru, ky, price, full, dru, dky) in enumerate([
                      ("style_classic", "Классические с подхватами", "Байлагычтуу классикалык пардалар", "250", "2.20",
                       "Мягкие складки и подхваты — для гостиной и спальни.", "Жумшак бүктөмдөр жана байлагычтар — конок бөлмө жана уктоочу бөлмө үчүн."),
                      ("style_straight", "Прямые современные", "Түз заманбап пардалар", "200", "2.00",
                       "Лаконичные прямые полотна.", "Жөнөкөй түз полотнолор."),
                      ("style_roman", "Римские", "Рим пардалары", "450", "1.10",
                       "Горизонтальные складки, компактно и удобно.", "Туурасынан бүктөлөт, ыкчам жана ыңгайлуу."),
                      ("style_valance", "С ламбрекеном", "Ламбрекендүү пардалар", "350", "2.50",
                       "Торжественный вариант с верхней декоративной частью.", "Үстүнкү жасалгасы бар салтанаттуу вариант."),
                  ], 1)]
        fabrics = [make(Fabric, img, order=i, name_ru=ru, name_ky=ky, price=D(price), consumption_coefficient=D(k),
                        description_ru=dru, description_ky=dky)
                   for i, (img, ru, ky, price, k, dru, dky) in enumerate([
                       ("fabric_linen", "Лён", "Зыгыр кездемеси", "650", "1.05", "Натуральная фактура.", "Табигый фактура."),
                       ("fabric_blackout", "Блэкаут", "Блэкаут", "780", "1.00", "Плотная ткань, задерживает свет.", "Калың кездеме, жарыкты өткөрбөйт."),
                       ("fabric_velvet", "Бархат", "Баркыт", "1100", "1.10", "Мягкий, с благородным блеском.", "Жумшак, назик жалтырагы бар."),
                       ("fabric_tulle", "Тюль вуаль", "Тюль (вуаль)", "320", "1.00", "Лёгкая полупрозрачная ткань.", "Жеңил, жарым тунук кездеме."),
                   ], 1)]
        colors = [make(Color, order=i, name_ru=ru, name_ky=ky, hex_code=code, price=D(extra))
                  for i, (ru, ky, code, extra) in enumerate([
                      ("Слоновая кость", "Пил сөөгү түсү", "#F1E9D8", "0"),
                      ("Бежевый", "Беж", "#D2BC97", "0"),
                      ("Песочный", "Кум түсү", "#C4A97F", "0"),
                      ("Тауп", "Боз күрөң", "#9C8873", "0"),
                      ("Кофейный", "Кофе түсү", "#6E503C", "0"),
                      ("Приглушённое золото", "Бозомтук алтын", "#B39358", "60"),
                  ], 1)]
        decorations = [make(Decoration, img, order=i, name_ru=ru, name_ky=ky, price=D(price), unit=unit)
                       for i, (img, ru, ky, price, unit) in enumerate([
                           ("deco_tieback", "Подхват с кистью", "Чачылуу байлагыч", "350", "piece"),
                           ("deco_fringe", "Бахрома", "Чачы", "180", "meter"),
                           ("deco_lambrequin", "Декоративный ламбрекен", "Жасалга ламбрекен", "900", "meter"),
                           ("deco_rod", "Карниз с кольцами", "Шакекчелүү карниз", "600", "meter"),
                       ], 1)]
        for i, (ru, ky, price, unit) in enumerate([("Доставка", "Жеткирүү", "300", "order"),
                                                   ("Установка (монтаж)", "Орнотуу", "500", "window")], 1):
            make(Service, order=i, name_ru=ru, name_ky=ky, price=D(price), unit=unit)

        demo_ru = "Демонстрационный пример с нарисованной иллюстрацией. Это не реальный заказ."
        demo_ky = "Тартылган сүрөтү бар демо мисал. Бул чыныгы буйрутма эмес."
        for i, (ru, ky, style, fabric, color, deco, size) in enumerate([
                ("Светлая гостиная", "Жарык конок бөлмө", 0, 0, 2, [0], (220, 270, 1)),
                ("Кофейные портьеры в спальню", "Уктоочу бөлмөгө кофе түстүү пардалар", 1, 2, 4, [3], (180, 260, 1)),
                ("Зал с ламбрекеном", "Ламбрекендүү зал", 3, 1, 3, [0, 1], (300, 280, 1)),
                ("Римская штора на кухню", "Ашканага Рим пардасы", 2, 0, 1, [], (140, 160, 2)),
        ], 1):
            project = Project.objects.create(
                name_ru=ru, name_ky=ky, description_ru=demo_ru, description_ky=demo_ky, style=styles[style],
                fabric=fabrics[fabric], color=colors[color], width_cm=size[0], height_cm=size[1], windows=size[2],
                is_demo=True, is_featured=i <= 3, order=i)
            project.decorations.set([decorations[n] for n in deco])
            for n, suffix in enumerate("ab", 1):
                make(ProjectPhoto, f"project{i}{suffix}", project=project, order=n)

        company = SiteSettings.load()
        company.demo_mode = True
        company.save()
        CalculationSettings.load()
        self.stdout.write(self.style.SUCCESS("Demonstration data loaded. Replace prices and photos in /admin."))

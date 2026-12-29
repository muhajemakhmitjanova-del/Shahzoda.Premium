import uuid
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from .i18n import L, current_lang
from .images import process_upload, validate_photo

NON_NEGATIVE = [MinValueValidator(Decimal("0"))]
COEFFICIENT = [MinValueValidator(Decimal("0.5")), MaxValueValidator(Decimal("10"))]


def photo_field(upload_to, label=None, blank=True):
    return models.ImageField(label or L("Фотография", "Сүрөт"), upload_to=upload_to,
                             blank=blank, validators=[validate_photo])


def price_field(label, **kwargs):
    kwargs.setdefault("help_text", L("В сомах. Пусто — цена неизвестна, расчёт будет отмечен как неполный.",
                                     "Сом менен. Бош калса — баа белгисиз, эсеп толук эмес деп белгиленет."))
    return models.DecimalField(label, max_digits=10, decimal_places=2, null=True, blank=True,
                               validators=NON_NEGATIVE, **kwargs)


class Translated(models.Model):
    class Meta:
        abstract = True

    def loc(self, field, lang=None):
        lang = lang or current_lang()
        other = "ru" if lang == "ky" else "ky"
        return getattr(self, f"{field}_{lang}") or getattr(self, f"{field}_{other}")

    def both(self, field="name"):
        return {"ru": self.loc(field, "ru"), "ky": self.loc(field, "ky")}

    def save(self, *args, **kwargs):
        for field in self._meta.fields:
            if isinstance(field, models.ImageField):
                process_upload(getattr(self, field.name))
        super().save(*args, **kwargs)


class CatalogItem(Translated):
    name_ru = models.CharField(L("Название (русский)", "Аталышы (орусча)"), max_length=120)
    name_ky = models.CharField(L("Название (кыргызский)", "Аталышы (кыргызча)"), max_length=120)
    description_ru = models.TextField(L("Описание (русский)", "Сүрөттөмөсү (орусча)"), blank=True)
    description_ky = models.TextField(L("Описание (кыргызский)", "Сүрөттөмөсү (кыргызча)"), blank=True)
    image = photo_field("catalog/")
    order = models.PositiveIntegerField(L("Порядок", "Иреттик номери"), default=0)
    is_active = models.BooleanField(L("Показывать на сайте", "Сайтта көрсөтүү"), default=True)

    class Meta:
        abstract = True
        ordering = ["order", "id"]

    def __str__(self):
        return self.loc("name")


class CurtainStyle(CatalogItem):
    price = price_field(L("Пошив за м²", "Тигүү баасы, м² үчүн"))
    fullness = models.DecimalField(
        L("Коэффициент сборки", "Бүрүү коэффициенти"), max_digits=4, decimal_places=2, null=True, blank=True,
        validators=COEFFICIENT,
        help_text=L("Во сколько раз ткань шире окна. Пусто — значение из настроек расчёта.",
                    "Кездеме терезеден канча эсе кенен. Бош болсо — эсептөө жөндөөлөрүндөгү маани."))
    unit_code = "sewing_m2"

    class Meta(CatalogItem.Meta):
        verbose_name = L("фасон", "фасон")
        verbose_name_plural = L("Фасоны штор", "Парда фасондору")


class Fabric(CatalogItem):
    price = price_field(L("Цена ткани за м²", "Кездеменин баасы, м² үчүн"))
    consumption_coefficient = models.DecimalField(
        L("Коэффициент расхода ткани", "Кездеменин сарпталуу коэффициенти"), max_digits=4, decimal_places=2,
        default=Decimal("1.00"), validators=COEFFICIENT,
        help_text=L("1.00 — без поправки; 1.15 — на 15% больше (например, для подгонки рисунка).",
                    "1.00 — түзөтүүсүз; 1.15 — 15% көбүрөөк (мисалы, оюуну дал келтирүү үчүн)."))
    unit_code = "fabric_m2"

    class Meta(CatalogItem.Meta):
        verbose_name = L("ткань", "кездеме")
        verbose_name_plural = L("Ткани", "Кездемелер")


class Color(CatalogItem):
    hex_code = models.CharField(
        L("Код цвета", "Түстүн коду"), max_length=7, default="#D8C7AA",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", L("Формат: #RRGGBB", "Формат: #RRGGBB"))])
    price = models.DecimalField(
        L("Доплата за м² ткани", "Кездеменин м² үчүн кошумча акы"), max_digits=10, decimal_places=2,
        default=Decimal("0"), validators=NON_NEGATIVE)
    unit_code = "fabric_m2"

    class Meta(CatalogItem.Meta):
        verbose_name = L("цвет", "түс")
        verbose_name_plural = L("Цвета", "Түстөр")


class Decoration(CatalogItem):
    UNITS = [
        ("piece", L("за штуку (на каждое окно)", "даанасына (ар бир терезеге)")),
        ("window", L("за окно (комплект)", "бир терезеге (комплект)")),
        ("meter", L("за метр ширины окна", "терезе туурасынын метрине")),
        ("m2", L("за м² окна", "терезенин м² үчүн")),
    ]
    price = price_field(L("Цена", "Баасы"))
    unit = models.CharField(L("Единица цены", "Баанын бирдиги"), max_length=10, choices=UNITS, default="piece")

    @property
    def unit_code(self):
        return self.unit

    class Meta(CatalogItem.Meta):
        verbose_name = L("декор / аксессуар", "жасалга / аксессуар")
        verbose_name_plural = L("Декор и аксессуары", "Жасалгалар жана аксессуарлар")


class Service(CatalogItem):
    UNITS = [
        ("order", L("за весь заказ", "бүт буйрутмага")),
        ("window", L("за окно", "бир терезеге")),
        ("meter", L("за метр ширины окна", "терезе туурасынын метрине")),
        ("m2", L("за м² окна", "терезенин м² үчүн")),
    ]
    price = price_field(L("Цена", "Баасы"))
    unit = models.CharField(L("Единица цены", "Баанын бирдиги"), max_length=10, choices=UNITS, default="order")

    @property
    def unit_code(self):
        return self.unit

    class Meta(CatalogItem.Meta):
        verbose_name = L("услуга", "кызмат")
        verbose_name_plural = L("Услуги (доставка, монтаж и др.)", "Кызматтар (жеткирүү, орнотуу ж.б.)")


class Project(Translated):
    name_ru = models.CharField(L("Название (русский)", "Аталышы (орусча)"), max_length=150)
    name_ky = models.CharField(L("Название (кыргызский)", "Аталышы (кыргызча)"), max_length=150)
    description_ru = models.TextField(L("Описание (русский)", "Сүрөттөмөсү (орусча)"), blank=True)
    description_ky = models.TextField(L("Описание (кыргызский)", "Сүрөттөмөсү (кыргызча)"), blank=True)
    style = models.ForeignKey(CurtainStyle, models.SET_NULL, null=True, blank=True, verbose_name=L("Фасон", "Фасон"))
    fabric = models.ForeignKey(Fabric, models.SET_NULL, null=True, blank=True, verbose_name=L("Ткань", "Кездеме"))
    color = models.ForeignKey(Color, models.SET_NULL, null=True, blank=True, verbose_name=L("Цвет", "Түс"))
    decorations = models.ManyToManyField(Decoration, blank=True, verbose_name=L("Декор", "Жасалгалар"))
    width_cm = models.PositiveIntegerField(L("Ширина окна, см", "Терезенин туурасы, см"), null=True, blank=True)
    height_cm = models.PositiveIntegerField(L("Высота, см", "Бийиктиги, см"), null=True, blank=True)
    windows = models.PositiveIntegerField(L("Количество окон", "Терезелердин саны"), null=True, blank=True)
    is_demo = models.BooleanField(L("Демонстрационный пример (не настоящая работа)", "Демо мисал (чыныгы иш эмес)"),
                                  default=False)
    is_featured = models.BooleanField(L("Показывать на главной", "Башкы бетте көрсөтүү"), default=False)
    is_active = models.BooleanField(L("Показывать на сайте", "Сайтта көрсөтүү"), default=True)
    order = models.PositiveIntegerField(L("Порядок", "Иреттик номери"), default=0)

    class Meta:
        ordering = ["order", "-id"]
        verbose_name = L("работа", "иш")
        verbose_name_plural = L("Наши работы (галерея)", "Биздин иштер (галерея)")

    def __str__(self):
        return self.loc("name")

    @property
    def cover(self):
        photos = list(self.photos.all())
        return photos[0].image if photos else None


class ProjectPhoto(Translated):
    project = models.ForeignKey(Project, models.CASCADE, related_name="photos")
    image = photo_field("projects/", blank=False)
    order = models.PositiveIntegerField(L("Порядок", "Иреттик номери"), default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = L("фотография", "сүрөт")
        verbose_name_plural = L("Фотографии (первая — обложка)", "Сүрөттөр (биринчиси — мукаба)")

    def __str__(self):
        return f"#{self.order}"


class Singleton(Translated):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]


class SiteSettings(Singleton):
    hero_title_ru = models.CharField(L("Заголовок на главной (русский)", "Башкы аталыш (орусча)"), max_length=150,
                                     default="Шторы, сшитые для вашего дома")
    hero_title_ky = models.CharField(L("Заголовок на главной (кыргызский)", "Башкы аталыш (кыргызча)"), max_length=150,
                                     default="Үйүңүзгө ылайыктап тигилген пардалар")
    hero_text_ru = models.TextField(L("Текст под заголовком (русский)", "Аталыш астындагы текст (орусча)"), blank=True,
                                    default="Подберите фасон, ткань и цвет и заранее узнайте примерную стоимость.")
    hero_text_ky = models.TextField(L("Текст под заголовком (кыргызский)", "Аталыш астындагы текст (кыргызча)"), blank=True,
                                    default="Фасонду, кездемени жана түстү тандап, болжолдуу баасын алдын ала билиңиз.")
    hero_image = photo_field("site/", L("Главное фото", "Башкы сүрөт"))
    about_ru = models.TextField(L("О компании (русский)", "Компания жөнүндө (орусча)"), blank=True,
                                default="Мы небольшое ателье и шьём шторы по индивидуальным размерам.")
    about_ky = models.TextField(L("О компании (кыргызский)", "Компания жөнүндө (кыргызча)"), blank=True,
                                default="Биз чакан ательебиз жана пардаларды жеке өлчөм боюнча тигебиз.")
    phone = models.CharField(L("Телефон", "Телефон"), max_length=40, blank=True)
    whatsapp = models.CharField(
        L("Номер WhatsApp", "WhatsApp номери"), max_length=20, blank=True,
        validators=[RegexValidator(r"^\+?[0-9 ()-]{9,20}$", L("Введите номер с кодом страны.", "Номерди өлкө коду менен жазыңыз."))],
        help_text=L("С кодом страны, например +996 555 123456", "Өлкө коду менен, мисалы +996 555 123456"))
    telegram = models.CharField(
        L("Имя пользователя Telegram", "Telegram колдонуучу аты"), max_length=33, blank=True,
        validators=[RegexValidator(r"^@?[A-Za-z0-9_]{4,32}$", L("Только латиница, цифры и _.", "Латын тамгалары, сандар жана _ гана."))])
    address_ru = models.CharField(L("Адрес (русский)", "Дарек (орусча)"), max_length=200, blank=True)
    address_ky = models.CharField(L("Адрес (кыргызский)", "Дарек (кыргызча)"), max_length=200, blank=True)
    hours_ru = models.CharField(L("Время работы (русский)", "Иш убактысы (орусча)"), max_length=120, blank=True)
    hours_ky = models.CharField(L("Время работы (кыргызский)", "Иш убактысы (кыргызча)"), max_length=120, blank=True)
    demo_mode = models.BooleanField(
        L("Показывать предупреждение «демонстрационные данные»", "«Демо маалымат» эскертүүсүн көрсөтүү"), default=False,
        help_text=L("Выключите после того, как внесёте настоящие цены и фото.",
                    "Чыныгы бааларды жана сүрөттөрдү киргизгенден кийин өчүрүңүз."))

    class Meta:
        verbose_name = L("информация о компании", "компания жөнүндө маалымат")
        verbose_name_plural = L("Информация о компании и контакты", "Компания маалыматы жана байланыш")

    def __str__(self):
        return str(self._meta.verbose_name_plural)

    @property
    def whatsapp_digits(self):
        return "".join(ch for ch in self.whatsapp if ch.isdigit())

    @property
    def telegram_name(self):
        return self.telegram.lstrip("@")


class CalculationSettings(Singleton):
    SEWING_BASIS = [
        ("finished", L("Площадь полотна: ширина × сборка × высота", "Полотно аянты: туурасы × бүрүү × бийиктиги")),
        ("window", L("Площадь окна: ширина × высота", "Терезе аянты: туурасы × бийиктиги")),
        ("consumption", L("Расход ткани (с припусками)", "Кездеменин сарпталышы (кошумчалар менен)")),
    ]
    default_fullness = models.DecimalField(L("Коэффициент сборки по умолчанию", "Демейки бүрүү коэффициенти"),
                                           max_digits=4, decimal_places=2, default=Decimal("2.00"), validators=COEFFICIENT)
    side_allowance_cm = models.PositiveIntegerField(L("Припуск по ширине на окно, см", "Туурасына кошумча, см (бир терезеге)"),
                                                    default=10, validators=[MaxValueValidator(100)])
    hem_allowance_cm = models.PositiveIntegerField(L("Припуск по высоте (подгибы), см", "Бийиктигине кошумча (бүктөм), см"),
                                                   default=20, validators=[MaxValueValidator(100)])
    waste_percent = models.DecimalField(L("Запас ткани, %", "Кездеменин запасы, %"), max_digits=5, decimal_places=2,
                                        default=Decimal("5"), validators=NON_NEGATIVE + [MaxValueValidator(Decimal("100"))])
    sewing_basis = models.CharField(L("Как считать площадь пошива", "Тигүү аянтын кантип эсептөө"), max_length=20,
                                    choices=SEWING_BASIS, default="finished")

    class Meta:
        verbose_name = L("настройки расчёта", "эсептөө жөндөөлөрү")
        verbose_name_plural = L("Настройки расчёта", "Эсептөө жөндөөлөрү")

    def __str__(self):
        return str(self._meta.verbose_name_plural)


class Calculation(models.Model):
    """Snapshot of one estimate. Contains no customer data."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(L("Дата", "Күнү"), auto_now_add=True)
    data = models.JSONField()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = L("расчёт клиента", "кардардын эсеби")
        verbose_name_plural = L("Расчёты клиентов (анонимные)", "Кардарлардын эсептери (анонимдүү)")

    def __str__(self):
        return f"{self.created_at:%d.%m.%Y %H:%M}"

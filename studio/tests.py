import io
import shutil
import tempfile
from decimal import Decimal as D
from urllib.parse import parse_qs, urlparse

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from pypdf import PdfReader

from .calculator import calculate
from .i18n import TEXTS
from .models import (Calculation, CalculationSettings, Color, CurtainStyle, Decoration, Fabric, Project,
                     ProjectPhoto, Service, SiteSettings)

MEDIA = tempfile.mkdtemp(prefix="shahzoda-test-")


def png(name="a.png", color=(180, 150, 110), size=(2400, 1200)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=MEDIA)
class Base(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.style = CurtainStyle.objects.create(name_ru="Классика", name_ky="Классика кы", price=D("200"), fullness=D("2"))
        self.fabric = Fabric.objects.create(name_ru="Лён", name_ky="Зыгыр", price=D("500"), consumption_coefficient=D("1"))
        self.color = Color.objects.create(name_ru="Беж", name_ky="Беж кы")
        self.deco = Decoration.objects.create(name_ru="Подхват", name_ky="Байлагыч", price=D("100"), unit="piece")
        self.service = Service.objects.create(name_ru="Доставка", name_ky="Жеткирүү", price=D("300"), unit="order")
        config = CalculationSettings.load()
        config.side_allowance_cm, config.hem_allowance_cm, config.waste_percent = 0, 0, D("0")
        config.save()

    def payload(self, **extra):
        data = {"style": self.style.pk, "fabric": self.fabric.pk, "color": self.color.pk,
                "width": "200", "height": "250", "windows": "2"}
        data.update(extra)
        return data

    def submit(self, **extra):
        response = self.client.post("/calculator/", self.payload(**extra))
        self.assertEqual(response.status_code, 302, response.content.decode()[-3000:])
        return Calculation.objects.first(), response.url


class CalculationTests(Base):
    def test_formula_and_breakdown(self):
        calc, _ = self.submit(decorations=[self.deco.pk], services=[self.service.pk], **{f"qty_{self.deco.pk}": "2"})
        # fabric 2*2.5*2*2 = 20 m2 *500 = 10000; sewing 20*200 = 4000; decoration 2*2*100 = 400; delivery 300
        self.assertEqual(calc.data["consumption"], "20.00")
        self.assertEqual([l["amount"] for l in calc.data["lines"]], ["10000", "4000", "400", "300"])
        self.assertEqual(calc.data["total"], "14700")
        self.assertTrue(calc.data["complete"])

    def test_coefficients_allowances_and_bases(self):
        config = CalculationSettings.load()
        config.side_allowance_cm, config.hem_allowance_cm, config.waste_percent = 10, 20, D("10")
        config.sewing_basis = "window"
        self.fabric.consumption_coefficient = D("1.2")
        self.style.fullness = None
        config.default_fullness = D("3")
        result = calculate(style=self.style, fabric=self.fabric, color=self.color, decorations=[], services=[],
                           width_cm=100, height_cm=200, windows=1, config=config)
        self.assertEqual(result["consumption"], "9.00")  # 3.1*2.2*1.2*1.1 = 9.0024
        self.assertEqual(result["lines"][1]["quantity"], "2.00")

    def test_price_change_affects_only_new_calculations(self):
        old, _ = self.submit()
        self.fabric.price = D("600")
        self.fabric.save()
        new, _ = self.submit()
        self.assertEqual((old.data["total"], new.data["total"]), ("14000", "16000"))

    def test_missing_price_marks_incomplete(self):
        self.fabric.price = None
        self.fabric.save()
        calc, url = self.submit()
        self.assertFalse(calc.data["complete"])
        self.assertContains(self.client.get(url), "Расчёт неполный")

    def test_validation_messages_both_languages(self):
        for lang, required, number in (("ru", "Это поле обязательно.", "Введите число."),
                                       ("ky", "Бул талааны толтуруу милдеттүү.", "Сан киргизиңиз.")):
            self.client.cookies["django_language"] = lang
            response = self.client.post("/calculator/", {"width": "abc"})
            self.assertContains(response, required)
            self.assertContains(response, number)
        for bad in ("NaN", "Infinity", "-5", "99999999", "150.5", "²"):
            self.assertEqual(self.client.post("/calculator/", self.payload(width=bad)).status_code, 200, bad)
        for field in ("style", "fabric", "color", "decorations", "services"):
            response = self.client.post("/calculator/", self.payload(**{field: "999999"}))
            self.assertEqual(response.status_code, 200, field)
        self.assertEqual(Calculation.objects.count(), 0)

    def test_inactive_item_rejected(self):
        self.fabric.is_active = False
        self.fabric.save()
        self.assertEqual(self.client.post("/calculator/", self.payload()).status_code, 200)

    def test_csrf_enforced(self):
        client = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(client.post("/calculator/", self.payload()).status_code, 403)


class ResultTests(Base):
    def test_text_pdf_and_share_links_in_both_languages(self):
        company = SiteSettings.load()
        company.whatsapp, company.telegram = "+996 555 123456", "@shahzoda_test"
        company.save()
        _, url = self.submit(decorations=[self.deco.pk], services=[self.service.pk])
        for lang, fabric, title in (("ru", "Лён", "Ваш расчёт"), ("ky", "Зыгыр", "Сиздин эсебиңиз")):
            self.client.cookies["django_language"] = lang
            page = self.client.get(url)
            text = page.context["text"]
            for expected in (fabric, "200", "250", "14 500", title):
                self.assertIn(expected, text)
            wa = urlparse(page.context["share_whatsapp"])
            self.assertEqual(wa.netloc, "wa.me")
            self.assertEqual(parse_qs(wa.query)["text"][0], text)
            tg = urlparse(page.context["share_telegram"])
            self.assertEqual((tg.netloc, tg.path), ("t.me", "/share/url"))
            self.assertEqual(parse_qs(tg.query)["text"][0], text)
            self.assertIn(url, parse_qs(tg.query)["url"][0])
            self.assertTrue(page.context["send_whatsapp"].startswith("https://wa.me/996555123456?text="))
            pdf = self.client.get(url + "pdf/")
            self.assertEqual(pdf["Content-Type"], "application/pdf")
            self.assertIn("attachment", pdf["Content-Disposition"])
            content = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
            for expected in (fabric, title, "14 500"):
                self.assertIn(expected, content)

    def test_markup_in_names_is_escaped(self):
        self.fabric.name_ru = '<b>"x" & </para>'
        self.fabric.save()
        _, url = self.submit()
        self.assertNotContains(self.client.get(url), '<b>"x"')
        self.assertEqual(self.client.get(url + "pdf/").status_code, 200)

    def test_unknown_result_is_404(self):
        self.assertEqual(self.client.get("/result/00000000-0000-0000-0000-000000000000/").status_code, 404)


class PageTests(Base):
    def test_every_page_and_internal_link(self):
        call = Project.objects.create(name_ru="Работа", name_ky="Иш", style=self.style, fabric=self.fabric)
        ProjectPhoto.objects.create(project=call, image=png())
        _, result = self.submit()
        seen, queue = set(), ["/", result]
        import re
        for lang in ("ru", "ky"):
            self.client.cookies["django_language"] = lang
            seen, queue = set(), ["/", result]
            while queue:
                url = queue.pop()
                if url in seen or url.startswith(("/static/", "/admin")):
                    continue
                seen.add(url)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200, url)
                if response["Content-Type"].startswith("text/html"):
                    html = response.content.decode()
                    self.assertIn(f'<html lang="{lang}">', html)
                    queue += [u.replace("&amp;", "&") for u in re.findall(r'(?:href|src)="(/[^"#]*)"', html)]
            self.assertGreater(len(seen), 12)

    def test_language_switch(self):
        response = self.client.post("/i18n/setlang/", {"language": "ky", "next": "/catalog/"}, follow=True)
        self.assertContains(response, "Парда фасондору")

    def test_translations_complete(self):
        for key, pair in TEXTS.items():
            self.assertEqual(len(pair), 2, key)
            self.assertTrue(all(pair), key)

    def test_project_prefill(self):
        project = Project.objects.create(name_ru="П", name_ky="П", style=self.style, fabric=self.fabric,
                                         color=self.color, width_cm=210, height_cm=265, windows=3)
        project.decorations.add(self.deco)
        values = self.client.get(f"/calculator/?project={project.pk}").context["values"]
        self.assertEqual(
            [values[k] for k in ("style", "fabric", "color", "width", "height", "windows", "decorations")],
            [str(self.style.pk), str(self.fabric.pk), str(self.color.pk), "210", "265", "3", [str(self.deco.pk)]])
        self.assertEqual(self.client.get("/calculator/?project=abc").status_code, 200)

    def test_missing_pages(self):
        for url in ("/nope/", "/catalog/nope/", "/works/999/"):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_seed_command(self):
        for model in (CurtainStyle, Fabric, Color, Decoration, Service):
            model.objects.all().delete()
        call_command("seed_demo", stdout=io.StringIO())
        self.assertEqual(Project.objects.count(), 4)
        self.assertEqual(ProjectPhoto.objects.count(), 8)


class AdminTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_superuser("boss", "", "Very-strong-pass-92")

    def login(self):
        self.assertTrue(self.client.login(username="boss", password="Very-strong-pass-92"))

    def test_admin_protected(self):
        for url in ("/admin/", "/admin/studio/fabric/", "/admin/studio/fabric/add/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/admin/login/", response.url)

    def test_password_is_hashed_and_lockout(self):
        self.assertTrue(User.objects.get().password.startswith("pbkdf2_"))
        url = "/admin/login/?next=/admin/"
        for _ in range(5):
            self.assertEqual(self.client.post(url, {"username": "boss", "password": "x"}).status_code, 200)
        self.assertEqual(self.client.post(url, {"username": "boss", "password": "x"}).status_code, 429)

    def test_every_admin_page_opens(self):
        self.login()
        Project.objects.create(name_ru="П", name_ky="П")
        self.submit()
        for lang in ("ru", "ky"):
            self.client.cookies["django_language"] = lang
            for name in ("curtainstyle", "fabric", "color", "decoration", "service", "project", "calculation"):
                self.assertEqual(self.client.get(f"/admin/studio/{name}/").status_code, 200, name)
                if name != "calculation":
                    self.assertEqual(self.client.get(f"/admin/studio/{name}/add/").status_code, 200, name)
            for name in ("sitesettings", "calculationsettings"):
                self.assertEqual(self.client.get(f"/admin/studio/{name}/", follow=True).status_code, 200)
            pk = Calculation.objects.first().pk
            self.assertEqual(self.client.get(f"/admin/studio/calculation/{pk}/change/").status_code, 200)

    def test_create_edit_delete_with_image(self):
        self.login()
        data = {"name_ru": "Шёлк", "name_ky": "Жибек", "price": "900", "consumption_coefficient": "1.1",
                "order": "5", "is_active": "on", "image": png()}
        self.assertEqual(self.client.post(reverse("admin:studio_fabric_add"), data).status_code, 302)
        item = Fabric.objects.get(name_ru="Шёлк")
        with Image.open(item.image.path) as image:
            self.assertEqual((image.format, max(image.size)), ("JPEG", 1800))
        self.assertEqual(self.client.get(item.image.url).status_code, 200)
        self.assertContains(self.client.get("/catalog/fabrics/"), item.image.url)
        data.update(price="950")
        data.pop("image")
        url = reverse("admin:studio_fabric_change", args=[item.pk])
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertContains(self.client.get("/catalog/fabrics/"), "950")
        self.client.post(reverse("admin:studio_fabric_delete", args=[item.pk]), {"post": "yes"})
        self.assertFalse(Fabric.objects.filter(pk=item.pk).exists())

    def test_rejects_non_image(self):
        self.login()
        bad = SimpleUploadedFile("x.jpg", b"not an image", content_type="image/jpeg")
        response = self.client.post(reverse("admin:studio_fabric_add"), {
            "name_ru": "a", "name_ky": "b", "consumption_coefficient": "1", "order": "0", "image": bad})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Fabric.objects.filter(name_ru="a").exists())

    def test_project_multiple_upload_and_reorder(self):
        self.login()
        management = {"photos-TOTAL_FORMS": "0", "photos-INITIAL_FORMS": "0"}
        data = {"name_ru": "Новая", "name_ky": "Жаңы", "order": "0", "is_active": "on", **management,
                "new_photos": [png("1.png", (200, 0, 0)), png("2.png", (0, 0, 200))]}
        response = self.client.post(reverse("admin:studio_project_add"), data)
        self.assertEqual(response.status_code, 302)
        project = Project.objects.get(name_ru="Новая")
        first, second = project.photos.all()
        data = {"name_ru": "Новая", "name_ky": "Жаңы", "order": "0", "is_active": "on",
                "photos-TOTAL_FORMS": "2", "photos-INITIAL_FORMS": "2",
                "photos-0-id": first.pk, "photos-0-project": project.pk, "photos-0-order": "2",
                "photos-1-id": second.pk, "photos-1-project": project.pk, "photos-1-order": "1"}
        response = self.client.post(reverse("admin:studio_project_change", args=[project.pk]), data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(project.photos.values_list("pk", flat=True)), [second.pk, first.pk])
        self.assertEqual(Project.objects.get(pk=project.pk).cover.name, second.image.name)

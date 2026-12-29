from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve


def media(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)

urlpatterns = [
    path("favicon.ico", RedirectView.as_view(url="/static/img/favicon.svg")),
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    # Uploaded photographs. A production web server may serve /media/ directly instead.
    re_path(r"^media/(?P<path>.*)$", media),
    path("", include("studio.urls")),
]

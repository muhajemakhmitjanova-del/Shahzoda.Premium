from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("catalog/", views.catalog, name="catalog"),
    path("catalog/<slug:category>/", views.catalog, name="catalog_category"),
    path("works/", views.works, name="works"),
    path("works/<int:pk>/", views.project_detail, name="project"),
    path("calculator/", views.calculator_view, name="calculator"),
    path("contacts/", views.contacts, name="contacts"),
    path("result/<uuid:pk>/", views.result, name="result"),
    path("result/<uuid:pk>/pdf/", views.result_pdf, name="result_pdf"),
]

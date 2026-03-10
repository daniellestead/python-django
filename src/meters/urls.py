from django.urls import path

from . import views

app_name = "meters"
urlpatterns = [
    path("", views.meters, name="meters"),
    path("<str:meter_serial>/readings", views.ReadingsView.as_view(), name="readings"),
    path("upload_form/", views.upload_form, name="upload_form")
]
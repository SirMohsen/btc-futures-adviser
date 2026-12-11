from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("signals/save/", views.save_signal, name="save_signal"),
]

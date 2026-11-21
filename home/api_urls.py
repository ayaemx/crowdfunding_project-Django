from django.urls import path

from .api_views import home

urlpatterns = [path("", home, name="home")]

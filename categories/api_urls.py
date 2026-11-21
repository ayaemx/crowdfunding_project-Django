from django.urls import path

from .api_views import CategoryListView

urlpatterns = [path("", CategoryListView.as_view(), name="categories")]

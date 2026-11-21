from django.urls import path

from .api_views import PopularTagsView

urlpatterns = [path("", PopularTagsView.as_view(), name="tags")]

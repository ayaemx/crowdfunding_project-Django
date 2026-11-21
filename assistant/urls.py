from django.urls import path

from .views import CoachView, FindView

urlpatterns = [
    path("coach/", CoachView.as_view(), name="assistant-coach"),
    path("find/", FindView.as_view(), name="assistant-find"),
]

from rest_framework.routers import DefaultRouter

from .api_views import ProjectViewSet

router = DefaultRouter(trailing_slash=True)
router.register(r"", ProjectViewSet, basename="project")

urlpatterns = router.urls

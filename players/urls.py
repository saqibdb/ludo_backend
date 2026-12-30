from django.urls import path

from .views import PlayerCreateView, PlayerUpdateView

urlpatterns = [
    path("create/", PlayerCreateView.as_view(), name="player-create"),
    path("<int:pk>/update/", PlayerUpdateView.as_view(), name="player-update"),
]

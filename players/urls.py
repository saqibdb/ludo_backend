from django.urls import path

from .views import MyProfileView, PlayerCreateView, PlayerStatsView, PlayerUpdateView, PublicProfileView

urlpatterns = [
    path("create/", PlayerCreateView.as_view(), name="player-create"),
    path("<int:pk>/update/", PlayerUpdateView.as_view(), name="player-update"),
    path("profile/", MyProfileView.as_view(), name="player-profile"),
    path("stats/", PlayerStatsView.as_view(), name="player-stats"),
    path("<int:player_id>/", PublicProfileView.as_view(), name="player-public-profile"),
]

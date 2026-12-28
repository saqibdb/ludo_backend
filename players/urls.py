from django.urls import path

from .views import MyProfileView, PlayerStatsView, PublicProfileView

urlpatterns = [
    path("profile/", MyProfileView.as_view(), name="player-profile"),
    path("stats/", PlayerStatsView.as_view(), name="player-stats"),
    path("<int:player_id>/", PublicProfileView.as_view(), name="player-public-profile"),
]

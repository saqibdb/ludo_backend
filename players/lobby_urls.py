from django.urls import path

from .lobby_views import (
    LobbyCreateView,
    LobbyJoinView,
    LobbyLeaveView,
    LobbyReadyView,
    LobbySettingsView,
    LobbyStartView,
    PublicLobbyDetailView,
    PublicLobbyListView,
)

urlpatterns = [
    path("", LobbyCreateView.as_view(), name="lobby-create"),
    path("public/", PublicLobbyListView.as_view(), name="lobby-public"),
    path("join/", LobbyJoinView.as_view(), name="lobby-join"),
    path("<uuid:lobby_id>/", PublicLobbyDetailView.as_view(), name="lobby-detail"),
    path("<uuid:lobby_id>/leave/", LobbyLeaveView.as_view(), name="lobby-leave"),
    path("<uuid:lobby_id>/ready/", LobbyReadyView.as_view(), name="lobby-ready"),
    path("<uuid:lobby_id>/settings/", LobbySettingsView.as_view(), name="lobby-settings"),
    path("<uuid:lobby_id>/start/", LobbyStartView.as_view(), name="lobby-start"),
]

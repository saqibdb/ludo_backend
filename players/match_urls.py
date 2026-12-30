from django.urls import path

from .match_views import (
    PublicMatchDetailView,
    PublicMatchHistoryView,
    PublicMatchMovesView,
    MatchRematchView,
)

urlpatterns = [
    path("history/", PublicMatchHistoryView.as_view(), name="match-history"),
    path("<uuid:match_id>/", PublicMatchDetailView.as_view(), name="match-detail"),
    path("<uuid:match_id>/moves/", PublicMatchMovesView.as_view(), name="match-moves"),
    path("<uuid:match_id>/rematch/", MatchRematchView.as_view(), name="match-rematch"),
]

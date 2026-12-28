from django.urls import path

from .views import RoomActionView, RoomCreateView, RoomDetailView, RoomJoinView, RoomPlayersView

urlpatterns = [
    path("", RoomCreateView.as_view(), name="room-create"),
    path("join/", RoomJoinView.as_view(), name="room-join"),
    path("<int:room_id>/", RoomDetailView.as_view(), name="room-detail"),
    path("<int:room_id>/players/", RoomPlayersView.as_view(), name="room-players"),
    *[
        path(f"<int:room_id>/{action}/", RoomActionView.as_view(action=action), name=f"room-{action}")
        for action in ("leave", "ready", "unready", "start", "cancel")
    ],
]

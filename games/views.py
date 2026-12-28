from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Room
from .serializers import JoinRoomSerializer, RoomPlayerSerializer, RoomSerializer


def room_response(room, status_code=status.HTTP_200_OK):
    return Response(RoomSerializer(room).data, status=status_code)


def participant_room(user, room_id):
    from rest_framework.exceptions import NotFound

    try:
        return Room.objects.get(pk=room_id, players__user=user)
    except Room.DoesNotExist:
        raise NotFound("Room not found.")


class RoomAPIView(APIView):
    permission_classes = [IsAuthenticated]


class RoomCreateView(RoomAPIView):
    def post(self, request):
        serializer = RoomSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room = services.create_room(request.user, serializer.validated_data.get("max_players", 4))
        return room_response(room, status.HTTP_201_CREATED)


class RoomDetailView(RoomAPIView):
    def get(self, request, room_id):
        return room_response(participant_room(request.user, room_id))


class RoomJoinView(RoomAPIView):
    def post(self, request):
        serializer = JoinRoomSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room = services.join_room(request.user, serializer.validated_data["code"])
        return room_response(room)


class RoomPlayersView(RoomAPIView):
    def get(self, request, room_id):
        room = participant_room(request.user, room_id)
        return Response(RoomPlayerSerializer(room.players.all(), many=True).data)


class RoomActionView(RoomAPIView):
    action = None

    def post(self, request, room_id):
        if self.action == "ready":
            room = services.set_ready(request.user, room_id, True)
        elif self.action == "unready":
            room = services.set_ready(request.user, room_id, False)
        else:
            operation = {
                "leave": services.leave_room,
                "start": services.start_room,
                "cancel": services.cancel_room,
            }[self.action]
            room = operation(request.user, room_id)
        return room_response(room)

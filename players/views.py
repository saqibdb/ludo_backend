from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Player
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers

from .openapi import PlayerWriteSchema, error_responses
from .serializers import PlayerSerializer




_player_create_result = inline_serializer(
    name="PlayerCreateResult",
    fields={
        "playerid": serializers.IntegerField(),
        "username": serializers.CharField(),
        "deviceid": serializers.CharField(),
    },
)


@extend_schema_view(post=extend_schema(
    request=PlayerWriteSchema,
    responses={200: _player_create_result, 201: _player_create_result, **error_responses(400, 500)},
))
class PlayerCreateView(generics.CreateAPIView):

    serializer_class = PlayerSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def create(self, request, *args, **kwargs):
        deviceid = request.data.get("deviceid")

        # Check if player already exists for this device
        player = Player.objects.filter(deviceid=deviceid).first()

        if player:
            return Response(
                {
                    "playerid": player.id,
                    "username": player.username,
                    "deviceid": player.deviceid,
                },
                status=status.HTTP_200_OK,
            )

        # Create new player if deviceid does not exist
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        player = serializer.save()

        return Response(
            {
                "playerid": player.id,
                "username": player.username,
                "deviceid": player.deviceid,
            },
            status=status.HTTP_201_CREATED,
        )
        

@extend_schema_view(
    put=extend_schema(request=PlayerWriteSchema, responses={200: PlayerSerializer, **error_responses(400, 404, 500)}),
    patch=extend_schema(request=PlayerWriteSchema, responses={200: PlayerSerializer, **error_responses(400, 404, 500)}),
)
class PlayerUpdateView(generics.UpdateAPIView):
    serializer_class = PlayerSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    queryset = Player.objects.all()







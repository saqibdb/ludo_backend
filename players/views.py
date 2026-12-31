from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Player
from .serializers import PlayerSerializer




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
        

class PlayerUpdateView(generics.UpdateAPIView):
    serializer_class = PlayerSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    queryset = Player.objects.all()







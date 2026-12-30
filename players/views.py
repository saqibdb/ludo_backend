from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Player, PlayerProfile
from .serializers import PlayerProfileSerializer, PlayerSerializer, PublicPlayerSerializer


def get_profile(user):
    return PlayerProfile.objects.get_or_create(user=user, defaults={"username": f"player_{user.pk}"})[0]


class PlayerCreateView(generics.CreateAPIView):
    serializer_class = PlayerSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def create(self, request, *args, **kwargs):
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


class MyProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PlayerProfileSerializer

    def get_object(self):
        return get_profile(self.request.user)


class PublicProfileView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PublicPlayerSerializer
    queryset = PlayerProfile.objects.select_related("user")
    lookup_field = "user_id"
    lookup_url_kwarg = "player_id"


class PlayerStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = get_profile(request.user)
        return Response({key: getattr(profile, key) for key in ("games_played", "games_won", "games_lost")})

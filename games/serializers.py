from rest_framework import serializers

from .models import Room, RoomPlayer


class RoomPlayerSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = RoomPlayer
        fields = ("user_id", "ready", "joined_at")


class RoomSerializer(serializers.ModelSerializer):
    host_id = serializers.IntegerField(read_only=True)
    players = RoomPlayerSerializer(many=True, read_only=True)

    class Meta:
        model = Room
        fields = ("id", "code", "host_id", "max_players", "status", "created_at", "expires_at", "players")
        read_only_fields = ("id", "code", "host_id", "status", "created_at", "expires_at", "players")

    def validate_max_players(self, value):
        if not 2 <= value <= 4:
            raise serializers.ValidationError("Choose between 2 and 4 players.")
        return value


class JoinRoomSerializer(serializers.Serializer):
    code = serializers.CharField(min_length=8, max_length=8)

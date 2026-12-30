import re

from rest_framework import serializers

from .models import Player, PlayerProfile


class PlayerProfileSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user_id", read_only=True)
    date_joined = serializers.DateTimeField(source="user.date_joined", read_only=True)

    class Meta:
        model = PlayerProfile
        fields = ("id", "username", "avatar", "date_joined", "games_played", "games_won", "games_lost")
        read_only_fields = ("games_played", "games_won", "games_lost")

    def validate_username(self, value):
        if re.fullmatch(r"player_[0-9]+", value) and value != self.instance.username:
            raise serializers.ValidationError("This name is reserved for generated profiles.")
        return value


class PlayerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Player
        fields = ("id", "email", "username", "sec", "deviceid")
        read_only_fields = ("id",)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_username(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Username is required.")
        return value


class PublicPlayerSerializer(PlayerProfileSerializer):
    class Meta(PlayerProfileSerializer.Meta):
        read_only_fields = PlayerProfileSerializer.Meta.fields

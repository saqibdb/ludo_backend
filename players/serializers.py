import re

from django.db import transaction
from rest_framework import serializers

from .models import Player, PlayerProfile

GUEST_USERNAME_START = 1000
GUEST_USERNAME_RE = re.compile(r"^guest(\d+)$")


def next_guest_username():
    highest = GUEST_USERNAME_START - 1
    usernames = Player.objects.filter(username__startswith="guest").values_list("username", flat=True)
    for username in usernames:
        match = GUEST_USERNAME_RE.fullmatch(username)
        if match:
            highest = max(highest, int(match.group(1)))
    return f"guest{max(highest + 1, GUEST_USERNAME_START)}"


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
        extra_kwargs = {
            "email": {"required": False, "allow_blank": True},
            "username": {"required": False, "allow_blank": True},
            "sec": {"required": False, "allow_blank": True, "allow_null": True},
        }

    def validate_email(self, value):
        return value.strip().lower()

    def validate_username(self, value):
        return value.strip()

    def validate_sec(self, value):
        if value is None:
            return None
        value = value.strip()
        return value or None

    def validate(self, attrs):
        if self.instance is not None and "username" in attrs and not attrs["username"]:
            raise serializers.ValidationError({"username": "Username cannot be blank."})
        return attrs

    def create(self, validated_data):
        validated_data.setdefault("email", "")
        if not validated_data.get("sec"):
            validated_data["sec"] = None
        with transaction.atomic():
            if not validated_data.get("username"):
                validated_data["username"] = next_guest_username()
            return Player.objects.create(**validated_data)


class PublicPlayerSerializer(PlayerProfileSerializer):
    class Meta(PlayerProfileSerializer.Meta):
        read_only_fields = PlayerProfileSerializer.Meta.fields

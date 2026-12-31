from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Lobby, LobbyPlayer, Player, default_game_settings
from .services import validate_game_settings


class LobbyGameSettingsSchema(serializers.Serializer):
    six_to_start = serializers.BooleanField(required=False)
    extra_turn_on_six = serializers.BooleanField(required=False)
    extra_turn_on_kill = serializers.BooleanField(required=False)
    three_sixes_penalty = serializers.BooleanField(required=False)
    exact_roll_to_finish = serializers.BooleanField(required=False)
    safe_squares = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=51), required=False,
        help_text="Shared track positions. A boolean is also accepted on input to enable or disable defaults.",
    )
    turn_timeout = serializers.IntegerField(min_value=1, required=False, help_text="Seconds.")
    disconnect_timeout = serializers.IntegerField(min_value=1, required=False, help_text="Seconds.")


class PlayerReferenceSerializer(serializers.Serializer):
    player_id = serializers.PrimaryKeyRelatedField(queryset=Player.objects.all(), source="player")


class LobbyJoinSerializer(PlayerReferenceSerializer):
    lobby_code = serializers.CharField(max_length=32)


class LobbyReadySerializer(PlayerReferenceSerializer):
    is_ready = serializers.BooleanField()


class LobbyCreateSerializer(PlayerReferenceSerializer):
    lobby_type = serializers.ChoiceField(choices=Lobby.LobbyType.choices)
    max_players = serializers.IntegerField(min_value=2, max_value=4)
    settings = extend_schema_field(LobbyGameSettingsSchema)(serializers.JSONField(required=False, default=dict))

    def validate_settings(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Settings must be an object.")
        unknown = set(value) - set(default_game_settings())
        if unknown:
            raise serializers.ValidationError("Unsupported settings: " + ", ".join(sorted(unknown)))
        value = dict(value)
        if isinstance(value.get("safe_squares"), bool):
            value["safe_squares"] = default_game_settings()["safe_squares"] if value["safe_squares"] else []
        try:
            validate_game_settings(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        return value


class LobbySettingsSerializer(PlayerReferenceSerializer):
    lobby_type = serializers.ChoiceField(choices=Lobby.LobbyType.choices, required=False)
    max_players = serializers.IntegerField(min_value=2, max_value=4, required=False)
    settings = extend_schema_field(LobbyGameSettingsSchema)(serializers.JSONField(required=False))

    validate_settings = LobbyCreateSerializer.validate_settings

    def validate(self, attrs):
        if not any(key in attrs for key in ("lobby_type", "max_players", "settings")):
            raise serializers.ValidationError("Provide at least one lobby setting to update.")
        return attrs


class PlayerDisplaySerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = Player
        fields = ("id", "display_name")

    def get_display_name(self, player) -> str:
        return player.username or f"Player {player.pk}"


class LobbyPlayerSerializer(serializers.ModelSerializer):
    player_id = serializers.IntegerField(read_only=True)
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = LobbyPlayer
        fields = ("player_id", "display_name", "seat_number", "color", "is_ready", "connection_status")

    def get_display_name(self, member) -> str:
        return member.player.username or f"Player {member.player_id}"


class LobbyDetailSerializer(serializers.ModelSerializer):
    host = PlayerDisplaySerializer(read_only=True)
    players = LobbyPlayerSerializer(source="lobby_players", many=True, read_only=True)
    current_player_count = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()
    settings = extend_schema_field(LobbyGameSettingsSchema)(serializers.JSONField(read_only=True))

    class Meta:
        model = Lobby
        fields = ("id", "lobby_code", "host", "status", "lobby_type", "max_players",
                  "current_player_count", "available_seats", "settings", "players", "created_at")

    def get_current_player_count(self, lobby) -> int:
        return len(lobby.lobby_players.all())

    def get_available_seats(self, lobby) -> int:
        return max(0, lobby.max_players - self.get_current_player_count(lobby))


class PublicLobbySerializer(serializers.ModelSerializer):
    host_display_name = serializers.SerializerMethodField()
    current_player_count = serializers.IntegerField(read_only=True)
    available_seats = serializers.SerializerMethodField()

    class Meta:
        model = Lobby
        fields = ("id", "lobby_code", "host_display_name", "current_player_count",
                  "max_players", "available_seats", "created_at")

    def get_host_display_name(self, lobby) -> str:
        return lobby.host.username or f"Player {lobby.host_id}"

    def get_available_seats(self, lobby) -> int:
        return lobby.max_players - lobby.current_player_count

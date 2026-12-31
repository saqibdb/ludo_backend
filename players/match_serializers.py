"""Read-only representations for match snapshots and history."""

from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from .lobby_serializers import LobbyGameSettingsSchema, PlayerDisplaySerializer
from .models import Match, MatchMove, MatchPlayer, MatchToken, MatchTurn


class MatchTokenSerializer(serializers.ModelSerializer):
    class Meta:
        model = MatchToken
        fields = ("id", "token_number", "position", "status")
        read_only_fields = fields


class MatchPlayerSerializer(serializers.ModelSerializer):
    user = PlayerDisplaySerializer(read_only=True)
    tokens = MatchTokenSerializer(many=True, read_only=True)

    class Meta:
        model = MatchPlayer
        fields = ("id", "user", "color", "seat_number", "is_active", "is_winner", "tokens_finished", "tokens")
        read_only_fields = fields


class MatchTurnSerializer(serializers.ModelSerializer):
    class Meta:
        model = MatchTurn
        fields = ("id", "player", "turn_number", "dice_value", "status", "extra_turn", "rolled_at", "completed_at")
        read_only_fields = fields


class MatchSnapshotSerializer(serializers.ModelSerializer):
    players = MatchPlayerSerializer(source="match_players", many=True, read_only=True)
    current_turn = serializers.UUIDField(source="current_turn_id", read_only=True, allow_null=True)
    winner = PlayerDisplaySerializer(read_only=True, allow_null=True)
    active_turn = serializers.SerializerMethodField()
    latest_dice = serializers.SerializerMethodField()
    game_settings = extend_schema_field(LobbyGameSettingsSchema)(serializers.JSONField(read_only=True))

    class Meta:
        model = Match
        fields = ("id", "lobby", "status", "current_turn", "turn_number", "winner", "game_settings",
                  "version", "started_at", "finished_at", "players", "active_turn", "latest_dice")
        read_only_fields = fields

    @extend_schema_field(MatchTurnSerializer(allow_null=True))
    def get_active_turn(self, match):
        turn = match.turns.filter(status__in=(
            MatchTurn.Status.WAITING_FOR_ROLL, MatchTurn.Status.WAITING_FOR_MOVE,
        )).first()
        return MatchTurnSerializer(turn).data if turn else None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_latest_dice(self, match):
        return match.turns.exclude(dice_value__isnull=True).order_by("-turn_number").values_list("dice_value", flat=True).first()


class MatchMoveSerializer(serializers.ModelSerializer):
    turn_number = serializers.IntegerField(source="turn.turn_number", read_only=True)
    player = PlayerDisplaySerializer(source="player.user", read_only=True)
    color = serializers.CharField(source="player.color", read_only=True)
    token_number = serializers.IntegerField(source="token.token_number", read_only=True)
    captured_token = serializers.SerializerMethodField()

    class Meta:
        model = MatchMove
        fields = ("move_number", "turn_number", "player", "color", "token_number", "dice_value",
                  "from_position", "to_position", "move_type", "captured_token", "created_at")
        read_only_fields = fields

    @extend_schema_field(serializers.DictField(
        child=serializers.JSONField(), allow_null=True,
        help_text="Captured token ID, match-player ID and token number, or null.",
    ))
    def get_captured_token(self, move):
        if not move.captured_token_id:
            return None
        token = move.captured_token
        return {"id": str(token.pk), "player_id": token.player_id, "token_number": token.token_number}


class MatchHistorySerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="match_id", read_only=True)
    lobby_id = serializers.UUIDField(source="match.lobby_id", read_only=True)
    status = serializers.CharField(source="match.status", read_only=True)
    winner = PlayerDisplaySerializer(source="match.winner", read_only=True, allow_null=True)
    started_at = serializers.DateTimeField(source="match.started_at", read_only=True, allow_null=True)
    finished_at = serializers.DateTimeField(source="match.finished_at", read_only=True, allow_null=True)
    total_moves = serializers.IntegerField(read_only=True)

    class Meta:
        model = MatchPlayer
        fields = ("id", "lobby_id", "status", "color", "seat_number", "winner",
                  "started_at", "finished_at", "total_moves")
        read_only_fields = fields

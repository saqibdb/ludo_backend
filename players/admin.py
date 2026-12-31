from django.contrib import admin

from .models import Lobby, LobbyPlayer, Match, MatchEvent, MatchMove, MatchPlayer, MatchToken, MatchTurn, Player


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "deviceid", "email")
    search_fields = ("username", "email")


@admin.register(Lobby)
class LobbyAdmin(admin.ModelAdmin):
    list_display = ("id", "lobby_code", "host", "status", "lobby_type", "max_players", "created_at")
    list_filter = ("status", "lobby_type")
    search_fields = ("lobby_code", "host__username")
    list_select_related = ("host",)


@admin.register(LobbyPlayer)
class LobbyPlayerAdmin(admin.ModelAdmin):
    list_display = ("lobby", "player", "color", "seat_number", "is_ready", "connection_status")
    list_filter = ("color", "is_ready", "connection_status")
    search_fields = ("lobby__lobby_code", "player__username")
    list_select_related = ("lobby", "player")


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ("id", "lobby", "status", "winner", "turn_number", "started_at", "version")
    list_filter = ("status",)
    search_fields = ("lobby__lobby_code", "winner__username")
    list_select_related = ("lobby", "winner")


@admin.register(MatchPlayer)
class MatchPlayerAdmin(admin.ModelAdmin):
    list_display = ("match", "user", "color", "seat_number", "tokens_finished", "is_winner")
    list_filter = ("color", "is_active", "is_winner")
    search_fields = ("user__username", "match__lobby__lobby_code")
    list_select_related = ("match", "user")


@admin.register(MatchToken)
class MatchTokenAdmin(admin.ModelAdmin):
    list_display = ("player", "token_number", "position", "status", "updated_at")
    list_filter = ("status",)
    search_fields = ("player__user__username", "player__match__lobby__lobby_code")


@admin.register(MatchTurn)
class MatchTurnAdmin(admin.ModelAdmin):
    list_display = ("match", "player", "turn_number", "dice_value", "status")
    list_filter = ("status", "extra_turn")
    search_fields = ("player__user__username", "match__lobby__lobby_code")


@admin.register(MatchMove)
class MatchMoveAdmin(admin.ModelAdmin):
    list_display = ("match", "player", "token", "move_number", "move_type", "created_at")
    list_filter = ("move_type",)
    search_fields = ("player__user__username", "match__lobby__lobby_code")
    readonly_fields = ("match", "player", "turn", "token", "move_number", "dice_value", "from_position", "to_position", "move_type", "captured_token", "created_at")


@admin.register(MatchEvent)
class MatchEventAdmin(admin.ModelAdmin):
    list_display = ("match", "event_type", "player", "created_at")
    list_filter = ("event_type",)
    search_fields = ("player__user__username", "match__lobby__lobby_code")

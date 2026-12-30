from django.contrib import admin

from .models import Lobby, LobbyPlayer, Match, Player


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "email", "sec", "deviceid")
    search_fields = ("username", "email", "sec", "deviceid")


@admin.register(Lobby)
class LobbyAdmin(admin.ModelAdmin):
    list_display = ("id", "share_code", "host_player", "status", "max_players", "is_private")
    list_filter = ("status", "is_private")
    search_fields = ("share_code", "host_player__username")
    list_select_related = ("host_player",)


@admin.register(LobbyPlayer)
class LobbyPlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "lobby", "player", "placement", "is_ready", "connection_status")
    list_filter = ("is_ready", "connection_status")
    search_fields = ("lobby__share_code", "player__username")
    list_select_related = ("lobby", "player")


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ("id", "lobby", "status", "current_turn", "winner")
    list_filter = ("status", "current_turn")
    search_fields = ("lobby__share_code", "winner__username")
    list_select_related = ("lobby", "winner")

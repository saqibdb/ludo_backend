from django.contrib import admin

from .models import Player, PlayerProfile


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "email", "sec", "deviceid")
    search_fields = ("username", "email", "sec", "deviceid")


@admin.register(PlayerProfile)
class PlayerProfileAdmin(admin.ModelAdmin):
    list_display = ("username", "user", "games_played", "games_won", "games_lost")
    search_fields = ("username", "user__email")
    readonly_fields = ("games_played", "games_won", "games_lost")
    list_select_related = ("user",)

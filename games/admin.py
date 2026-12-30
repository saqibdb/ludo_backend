from django.contrib import admin

from .models import Game, Room, RoomPlayer


class RoomPlayerInline(admin.TabularInline):
    model = RoomPlayer
    extra = 0
    can_delete = False
    readonly_fields = ("user", "ready", "joined_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "code", "host", "max_players", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("code", "host__email")
    readonly_fields = ("code", "host", "max_players", "status", "created_at", "expires_at")
    inlines = (RoomPlayerInline,)


@admin.register(RoomPlayer)
class RoomPlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "room", "user", "ready", "joined_at")
    list_filter = ("ready",)
    search_fields = ("room__code", "user__email")
    readonly_fields = ("room", "user", "ready", "joined_at")


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("id", "room", "created_at")
    search_fields = ("room__code",)
    readonly_fields = ("room", "state", "created_at")

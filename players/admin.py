from django.contrib import admin

from .models import Player


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "email", "sec", "deviceid")
    search_fields = ("username", "email", "sec", "deviceid")

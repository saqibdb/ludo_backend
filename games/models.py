import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def room_expiry():
    return timezone.now() + timedelta(hours=24)


def room_code():
    return uuid.uuid4().hex[:8].upper()


class Room(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting"
        STARTED = "started"
        CANCELLED = "cancelled"

    code = models.CharField(max_length=8, unique=True, default=room_code)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="hosted_rooms")
    max_players = models.PositiveSmallIntegerField(default=4)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.WAITING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=room_expiry)


class RoomPlayer(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="players")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="room_memberships")
    ready = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("room", "user"), name="unique_room_player")]
        ordering = ("joined_at", "id")


class Game(models.Model):
    room = models.OneToOneField(Room, on_delete=models.CASCADE, related_name="game")
    state = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

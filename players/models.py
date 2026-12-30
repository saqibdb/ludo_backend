from django.conf import settings
from django.db import models


class Player(models.Model):
    email = models.CharField(max_length=254, blank=True, default="")
    username = models.CharField(max_length=32, blank=True, default="")
    sec = models.CharField(max_length=100, unique=True, blank=True, null=True)
    deviceid = models.CharField(max_length=255)

    def __str__(self):
        return self.username


class PlayerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="player_profile")
    username = models.CharField(max_length=32, unique=True)
    avatar = models.CharField(max_length=200, blank=True, default="")
    games_played = models.PositiveIntegerField(default=0)
    games_won = models.PositiveIntegerField(default=0)
    games_lost = models.PositiveIntegerField(default=0)

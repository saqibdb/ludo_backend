from django.db import models


class Player(models.Model):
    email = models.CharField(max_length=254, blank=True, default="")
    username = models.CharField(max_length=32, blank=True, default="")
    sec = models.CharField(max_length=100, unique=True, blank=True, null=True)
    deviceid = models.CharField(max_length=255)

    def __str__(self):
        return self.username

from django.db import models


class Player(models.Model):
    email = models.CharField(max_length=254, blank=True, default="")
    username = models.CharField(max_length=32, blank=True, default="")
    sec = models.CharField(max_length=100, unique=True, blank=True, null=True)
    deviceid = models.CharField(max_length=255)

    def __str__(self):
        return self.username


class Lobby(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        STARTING = "STARTING", "Starting"
        PLAYING = "PLAYING", "Playing"
        FINISHED = "FINISHED", "Finished"
        CLOSED = "CLOSED", "Closed"

    share_code = models.CharField(max_length=32, unique=True)
    host_player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="hosted_lobbies")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.WAITING)
    max_players = models.PositiveSmallIntegerField(default=4)
    is_private = models.BooleanField(default=False)

    def __str__(self):
        return self.share_code


class LobbyPlayer(models.Model):
    class ConnectionStatus(models.TextChoices):
        CONNECTED = "CONNECTED", "Connected"
        DISCONNECTED = "DISCONNECTED", "Disconnected"

    lobby = models.ForeignKey(Lobby, on_delete=models.CASCADE, related_name="lobby_players")
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="lobby_memberships")
    placement = models.PositiveSmallIntegerField()
    is_ready = models.BooleanField(default=False)
    connection_status = models.CharField(
        max_length=16,
        choices=ConnectionStatus.choices,
        default=ConnectionStatus.DISCONNECTED,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("lobby", "player"), name="unique_lobby_player"),
        ]

    def __str__(self):
        return f"{self.lobby_id} / {self.player_id}"


class Match(models.Model):
    class Status(models.TextChoices):
        PLAYING = "playing", "Playing"
        FINISHED = "finished", "Finished"

    lobby = models.ForeignKey(Lobby, on_delete=models.CASCADE, related_name="matches")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLAYING)
    current_turn = models.PositiveSmallIntegerField(
        choices=[(turn, str(turn)) for turn in range(1, 5)],
        default=1,
    )
    winner = models.ForeignKey(
        Player,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="won_matches",
    )

    def __str__(self):
        return f"Match {self.pk} in lobby {self.lobby_id}"

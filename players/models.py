import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Player(models.Model):
    email = models.CharField(max_length=254, blank=True, default="")
    username = models.CharField(max_length=32, blank=True, default="")
    sec = models.CharField(max_length=100, unique=True, blank=True, null=True)
    deviceid = models.CharField(max_length=255)

    def __str__(self):
        return self.username


# Historical migration 0005 imports this callable.
def room_code():
    return uuid.uuid4().hex[:8].upper()


def default_game_settings():
    return {
        "six_to_start": True,
        "extra_turn_on_six": True,
        "extra_turn_on_kill": True,
        "three_sixes_penalty": True,
        "exact_roll_to_finish": True,
        "safe_squares": [0, 8, 13, 21, 26, 34, 39, 47],
        "turn_timeout": 30,
        "disconnect_timeout": 120,
    }


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Color(models.TextChoices):
    RED = "RED", "Red"
    GREEN = "GREEN", "Green"
    YELLOW = "YELLOW", "Yellow"
    BLUE = "BLUE", "Blue"


def range_check(field, low, high, name):
    return models.CheckConstraint(
        condition=Q(**{field + "__gte": low, field + "__lte": high}), name=name
    )


def seat_field():
    return models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(4)])


def lobby_seat_field():
    return models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(3)])


class Lobby(UUIDModel):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        STARTING = "STARTING", "Starting"
        PLAYING = "PLAYING", "Playing"
        FINISHED = "FINISHED", "Finished"
        CLOSED = "CLOSED", "Closed"

    class LobbyType(models.TextChoices):
        PUBLIC = "PUBLIC", "Public"
        PRIVATE = "PRIVATE", "Private"

    lobby_code = models.CharField(max_length=32, unique=True, default=room_code)
    host = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="hosted_lobbies")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.WAITING, db_index=True)
    lobby_type = models.CharField(max_length=8, choices=LobbyType.choices, default=LobbyType.PUBLIC)
    max_players = models.PositiveSmallIntegerField(default=4, validators=[MinValueValidator(2), MaxValueValidator(4)])
    settings = models.JSONField(default=default_game_settings)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [range_check("max_players", 2, 4, "lobby_max_players_range")]

    def clean(self):
        super().clean()
        if not self._state.adding and self.max_players is not None:
            if self.lobby_players.count() > self.max_players:
                raise ValidationError({"max_players": "Capacity is below the current membership count."})

    def __str__(self):
        return self.lobby_code


class LobbyPlayer(UUIDModel):
    class ConnectionStatus(models.TextChoices):
        CONNECTED = "CONNECTED", "Connected"
        DISCONNECTED = "DISCONNECTED", "Disconnected"

    lobby = models.ForeignKey(Lobby, on_delete=models.PROTECT, related_name="lobby_players")
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="lobby_memberships")
    seat_number = lobby_seat_field()
    color = models.CharField(max_length=8, choices=Color.choices)
    is_ready = models.BooleanField(default=False)
    connection_status = models.CharField(max_length=16, choices=ConnectionStatus.choices, default=ConnectionStatus.DISCONNECTED)
    joined_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("lobby", "player"), name="unique_lobby_player"),
            models.UniqueConstraint(fields=("lobby", "seat_number"), name="unique_lobby_seat"),
            models.UniqueConstraint(fields=("lobby", "color"), name="unique_lobby_color"),
            range_check("seat_number", 0, 3, "lobby_seat_range"),
        ]
        ordering = ("seat_number",)

    def clean(self):
        super().clean()
        if not self.lobby_id:
            return
        lobby = Lobby.objects.filter(pk=self.lobby_id).first()
        if lobby is None:
            return
        others = LobbyPlayer.objects.filter(lobby_id=self.lobby_id).exclude(pk=self.pk)
        if others.count() >= lobby.max_players:
            raise ValidationError("The lobby is full.")

    def __str__(self):
        return f"{self.lobby_id} / {self.player_id}"


class Match(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        FINISHED = "FINISHED", "Finished"
        CANCELLED = "CANCELLED", "Cancelled"

    lobby = models.ForeignKey(Lobby, on_delete=models.PROTECT, related_name="matches")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    current_turn = models.ForeignKey("MatchPlayer", on_delete=models.SET_NULL, null=True, blank=True, related_name="current_in_matches")
    turn_number = models.PositiveIntegerField(default=0)
    winner = models.ForeignKey(Player, on_delete=models.PROTECT, null=True, blank=True, related_name="won_matches")
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    game_settings = models.JSONField(default=default_game_settings)
    version = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(version__gte=1), name="match_version_positive")]
        indexes = [models.Index(fields=("lobby", "status"), name="match_lobby_status_idx")]

    def clean(self):
        super().clean()
        if self.current_turn_id and not MatchPlayer.objects.filter(pk=self.current_turn_id, match_id=self.pk).exists():
            raise ValidationError({"current_turn": "The current player must belong to this match."})

    def __str__(self):
        return f"Match {self.pk}"


class MatchPlayer(UUIDModel):
    match = models.ForeignKey(Match, on_delete=models.PROTECT, related_name="match_players")
    user = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="match_participations")
    color = models.CharField(max_length=8, choices=Color.choices)
    seat_number = lobby_seat_field()
    is_active = models.BooleanField(default=True)
    is_winner = models.BooleanField(default=False)
    tokens_finished = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(4)])
    moves_count = models.PositiveIntegerField(default=0)
    joined_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("match", "user"), name="unique_match_user"),
            models.UniqueConstraint(fields=("match", "seat_number"), name="unique_match_seat"),
            models.UniqueConstraint(fields=("match", "color"), name="unique_match_color"),
            range_check("seat_number", 0, 3, "match_seat_range"),
            range_check("tokens_finished", 0, 4, "match_finished_tokens_range"),
        ]
        ordering = ("seat_number",)

    def __str__(self):
        return f"{self.match_id} / {self.user_id}"


class MatchToken(UUIDModel):
    class Status(models.TextChoices):
        IN_BASE = "IN_BASE", "In base"
        ACTIVE = "ACTIVE", "Active"
        IN_HOME_LANE = "IN_HOME_LANE", "In home lane"
        FINISHED = "FINISHED", "Finished"

    player = models.ForeignKey(MatchPlayer, on_delete=models.PROTECT, related_name="tokens")
    token_number = seat_field()
    position = models.SmallIntegerField(default=-1, validators=[MinValueValidator(-1), MaxValueValidator(57)])
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_BASE)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("player", "token_number"), name="unique_player_token"),
            range_check("token_number", 1, 4, "token_number_range"),
            range_check("position", -1, 57, "token_position_range"),
            models.CheckConstraint(
                condition=(
                    Q(position=-1, status="IN_BASE")
                    | Q(position__gte=0, position__lte=51, status="ACTIVE")
                    | Q(position__gte=52, position__lte=56, status="IN_HOME_LANE")
                    | Q(position=57, status="FINISHED")
                ),
                name="token_position_status",
            ),
        ]

    def clean(self):
        super().clean()
        valid = (
            (self.position == -1 and self.status == self.Status.IN_BASE)
            or (0 <= self.position <= 51 and self.status == self.Status.ACTIVE)
            or (52 <= self.position <= 56 and self.status == self.Status.IN_HOME_LANE)
            or (self.position == 57 and self.status == self.Status.FINISHED)
        )
        if not valid:
            raise ValidationError({"status": "Status does not match token position."})

    def __str__(self):
        return f"{self.player_id} / token {self.token_number}"


class MatchTurn(UUIDModel):
    class Status(models.TextChoices):
        WAITING_FOR_ROLL = "WAITING_FOR_ROLL", "Waiting for roll"
        WAITING_FOR_MOVE = "WAITING_FOR_MOVE", "Waiting for move"
        COMPLETED = "COMPLETED", "Completed"
        SKIPPED = "SKIPPED", "Skipped"

    match = models.ForeignKey(Match, on_delete=models.PROTECT, related_name="turns")
    player = models.ForeignKey(MatchPlayer, on_delete=models.PROTECT, related_name="turns")
    turn_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    dice_value = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(6)])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING_FOR_ROLL)
    extra_turn = models.BooleanField(default=False)
    rolled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("turn_number",)
        constraints = [
            models.UniqueConstraint(fields=("match", "turn_number"), name="unique_match_turn"),
            models.UniqueConstraint(fields=("match",), condition=Q(status__in=("WAITING_FOR_ROLL", "WAITING_FOR_MOVE")), name="one_active_match_turn"),
            models.CheckConstraint(condition=Q(dice_value__isnull=True) | Q(dice_value__gte=1, dice_value__lte=6), name="turn_dice_range"),
            models.CheckConstraint(condition=Q(turn_number__gte=1), name="turn_number_positive"),
        ]

    def clean(self):
        super().clean()
        if self.player_id and not MatchPlayer.objects.filter(pk=self.player_id, match_id=self.match_id).exists():
            raise ValidationError({"player": "Player must belong to this match."})


class MatchMove(UUIDModel):
    class MoveType(models.TextChoices):
        ENTER_FROM_BASE = "ENTER_FROM_BASE", "Enter from base"
        NORMAL_MOVE = "NORMAL_MOVE", "Normal move"
        CAPTURE = "CAPTURE", "Capture"
        ENTER_HOME_LANE = "ENTER_HOME_LANE", "Enter home lane"
        FINISH_TOKEN = "FINISH_TOKEN", "Finish token"

    match = models.ForeignKey(Match, on_delete=models.PROTECT, related_name="moves")
    player = models.ForeignKey(MatchPlayer, on_delete=models.PROTECT, related_name="moves")
    turn = models.ForeignKey(MatchTurn, on_delete=models.PROTECT, related_name="moves")
    token = models.ForeignKey(MatchToken, on_delete=models.PROTECT, related_name="moves")
    move_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    dice_value = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(6)])
    from_position = models.SmallIntegerField()
    to_position = models.SmallIntegerField()
    move_type = models.CharField(max_length=20, choices=MoveType.choices)
    captured_token = models.ForeignKey(MatchToken, on_delete=models.PROTECT, null=True, blank=True, related_name="capture_records")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("move_number",)
        constraints = [
            models.UniqueConstraint(fields=("match", "move_number"), name="unique_match_move"),
            range_check("dice_value", 1, 6, "move_dice_range"),
            range_check("from_position", -1, 57, "move_from_range"),
            range_check("to_position", -1, 57, "move_to_range"),
            models.CheckConstraint(condition=Q(move_number__gte=1), name="move_number_positive"),
        ]

    def clean(self):
        super().clean()
        if self.player_id and not MatchPlayer.objects.filter(pk=self.player_id, match_id=self.match_id).exists():
            raise ValidationError({"player": "Player must belong to this match."})
        if self.turn_id and not MatchTurn.objects.filter(pk=self.turn_id, match_id=self.match_id, player_id=self.player_id).exists():
            raise ValidationError({"turn": "Turn must belong to this player and match."})
        if self.token_id and not MatchToken.objects.filter(pk=self.token_id, player_id=self.player_id).exists():
            raise ValidationError({"token": "Token must belong to this player."})
        if self.captured_token_id and not MatchToken.objects.filter(pk=self.captured_token_id, player__match_id=self.match_id).exclude(player_id=self.player_id).exists():
            raise ValidationError({"captured_token": "Captured token must belong to an opponent in this match."})

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Match moves are append-only.")
        self.full_clean()
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Match moves are append-only.")


class MatchEvent(UUIDModel):
    class EventType(models.TextChoices):
        PLAYER_JOINED = "PLAYER_JOINED", "Player joined"
        PLAYER_DISCONNECTED = "PLAYER_DISCONNECTED", "Player disconnected"
        PLAYER_RECONNECTED = "PLAYER_RECONNECTED", "Player reconnected"
        DICE_ROLLED = "DICE_ROLLED", "Dice rolled"
        TOKEN_MOVED = "TOKEN_MOVED", "Token moved"
        TOKEN_CAPTURED = "TOKEN_CAPTURED", "Token captured"
        TURN_SKIPPED = "TURN_SKIPPED", "Turn skipped"
        PLAYER_WON = "PLAYER_WON", "Player won"
        MATCH_CANCELLED = "MATCH_CANCELLED", "Match cancelled"

    match = models.ForeignKey(Match, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=24, choices=EventType.choices)
    player = models.ForeignKey(MatchPlayer, on_delete=models.PROTECT, null=True, blank=True, related_name="events")
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [models.Index(fields=("match", "created_at"), name="match_event_time_idx")]

    def clean(self):
        super().clean()
        if self.player_id and not MatchPlayer.objects.filter(pk=self.player_id, match_id=self.match_id).exists():
            raise ValidationError({"player": "Player must belong to this match."})

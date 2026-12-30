"""Transactional lobby allocation and match initialization."""

from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone

from .models import Color, Lobby, LobbyPlayer, Match, MatchPlayer, MatchToken, MatchTurn, default_game_settings

SEAT_COLORS = (Color.RED, Color.GREEN, Color.YELLOW, Color.BLUE)


def validate_game_settings(settings):
    defaults = default_game_settings()
    if not isinstance(settings, dict):
        raise ValidationError("Game settings must be an object.")
    for key in ("six_to_start", "extra_turn_on_six", "extra_turn_on_kill", "three_sixes_penalty", "exact_roll_to_finish"):
        if not isinstance(settings.get(key, defaults[key]), bool):
            raise ValidationError(f"{key} must be a boolean.")
    squares = settings.get("safe_squares", defaults["safe_squares"])
    if not isinstance(squares, list) or any(type(n) is not int or not 0 <= n <= 51 for n in squares):
        raise ValidationError("safe_squares must contain board positions from 0 to 51.")
    for key in ("turn_timeout", "disconnect_timeout"):
        if type(settings.get(key, defaults[key])) is not int or settings.get(key, defaults[key]) <= 0:
            raise ValidationError(f"{key} must be a positive number of seconds.")


@transaction.atomic
def join_lobby(lobby_id, player):
    """Reserve a seat while holding the lobby lock. Disconnected members retain seats."""
    lobby = Lobby.objects.select_for_update().get(pk=lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise ValidationError("The lobby is not waiting.")
    members = list(LobbyPlayer.objects.filter(lobby=lobby))
    if any(member.player_id == player.pk for member in members):
        raise ValidationError("Player already belongs to the lobby.")
    if len(members) >= lobby.max_players:
        raise ValidationError("The lobby is full.")
    used_seats = {member.seat_number for member in members}
    used_colors = {member.color for member in members}
    seat = next(n for n in range(1, 5) if n not in used_seats)
    color = next(c for c in SEAT_COLORS if c not in used_colors)
    return LobbyPlayer.objects.create(
        lobby=lobby, player=player, seat_number=seat, color=color,
        connection_status=LobbyPlayer.ConnectionStatus.CONNECTED,
    )


@transaction.atomic
def initialize_match(lobby_id):
    """Create a complete match snapshot. All lobby membership changes must lock the lobby."""
    lobby = Lobby.objects.select_for_update().get(pk=lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise ValidationError("The lobby is not waiting.")
    if Match.objects.filter(lobby=lobby, status__in=(Match.Status.PENDING, Match.Status.IN_PROGRESS)).exists():
        raise ValidationError("The lobby already has an active match.")
    members = list(LobbyPlayer.objects.filter(lobby=lobby).order_by("seat_number"))
    if len(members) != lobby.max_players or len(members) < 2:
        raise ValidationError("The lobby must have its configured number of players.")
    if any(not member.is_ready or member.connection_status != LobbyPlayer.ConnectionStatus.CONNECTED for member in members):
        raise ValidationError("Every player must be ready and connected.")
    validate_game_settings(lobby.settings)
    settings = deepcopy(default_game_settings())
    settings.update(deepcopy(lobby.settings))
    now = timezone.now()
    match = Match.objects.create(lobby=lobby, game_settings=settings)
    participants = MatchPlayer.objects.bulk_create([
        MatchPlayer(match=match, user_id=member.player_id, color=member.color, seat_number=member.seat_number)
        for member in members
    ])
    MatchToken.objects.bulk_create([
        MatchToken(player=participant, token_number=number)
        for participant in participants for number in range(1, 5)
    ])
    first = participants[0]
    MatchTurn.objects.create(match=match, player=first, turn_number=1)
    match.current_turn = first
    match.turn_number = 1
    match.status = Match.Status.IN_PROGRESS
    match.started_at = now
    match.save(update_fields=("current_turn", "turn_number", "status", "started_at"))
    lobby.status = Lobby.Status.PLAYING
    lobby.started_at = now
    lobby.save(update_fields=("status", "started_at"))
    return match


def bump_match_version(match_id):
    """Call inside the transaction that changes authoritative state."""
    if not connection.in_atomic_block:
        raise RuntimeError("Match version changes require an atomic transaction.")
    Match.objects.filter(pk=match_id).update(version=F("version") + 1)

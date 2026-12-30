"""Transactional lobby allocation and match initialization."""

from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import F
from django.utils import timezone

from .models import Color, Lobby, LobbyPlayer, Match, MatchPlayer, MatchToken, MatchTurn, default_game_settings, room_code

SEAT_COLORS = (Color.RED, Color.GREEN, Color.YELLOW, Color.BLUE)


class GameStateConflict(ValidationError):
    pass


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


def merge_game_settings(current, changes):
    """Return a validated, independent settings snapshot with partial changes applied."""
    validate_game_settings(current)
    validate_game_settings(changes)
    unknown = set(changes) - set(default_game_settings())
    if unknown:
        raise ValidationError("Unsupported settings: " + ", ".join(sorted(unknown)))
    merged = deepcopy(default_game_settings())
    merged.update(deepcopy(current))
    merged.update(deepcopy(changes))
    validate_game_settings(merged)
    return merged


@transaction.atomic
def join_lobby(lobby_id, player):
    """Reserve a seat while holding the lobby lock. Disconnected members retain seats."""
    lobby = Lobby.objects.select_for_update().get(pk=lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise GameStateConflict("The lobby is not waiting.")
    if Match.objects.filter(lobby=lobby, status=Match.Status.PENDING).exists():
        raise GameStateConflict("The lobby is reserved for a pending rematch.")
    members = list(LobbyPlayer.objects.filter(lobby=lobby))
    if any(member.player_id == player.pk for member in members):
        raise GameStateConflict("Player already belongs to the lobby.")
    if len(members) >= lobby.max_players:
        raise GameStateConflict("The lobby is full.")
    used_seats = {member.seat_number for member in members}
    seat = next(n for n in range(4) if n not in used_seats)
    color = SEAT_COLORS[seat]
    return LobbyPlayer.objects.create(
        lobby=lobby, player=player, seat_number=seat, color=color,
        connection_status=LobbyPlayer.ConnectionStatus.CONNECTED,
    )


@transaction.atomic
def create_lobby(player, lobby_type, max_players, settings):
    validate_game_settings(settings)
    for _ in range(10):
        code = room_code()
        try:
            with transaction.atomic():
                lobby = Lobby.objects.create(
                    host=player, lobby_code=code, lobby_type=lobby_type,
                    max_players=max_players, settings=merge_game_settings({}, settings),
                )
            break
        except IntegrityError:
            if not Lobby.objects.filter(lobby_code=code).exists():
                raise
    else:
        raise ValidationError("Could not generate a lobby code.")
    LobbyPlayer.objects.create(
        lobby=lobby, player=player, seat_number=0, color=Color.RED, is_ready=True,
        connection_status=LobbyPlayer.ConnectionStatus.CONNECTED,
    )
    return lobby


@transaction.atomic
def leave_lobby(lobby_id, player):
    lobby = Lobby.objects.select_for_update().get(pk=lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise GameStateConflict("The lobby is not waiting.")
    member = LobbyPlayer.objects.get(lobby=lobby, player=player)
    member.delete()
    pending = Match.objects.filter(lobby=lobby, status=Match.Status.PENDING)
    pending.update(status=Match.Status.CANCELLED, finished_at=timezone.now(), version=F("version") + 1)
    remaining = lobby.lobby_players.order_by("seat_number").first()
    if remaining is None:
        lobby.status = Lobby.Status.CLOSED
        lobby.closed_at = timezone.now()
    elif lobby.host_id == player.pk:
        lobby.host_id = remaining.player_id
    lobby.save(update_fields=("host", "status", "closed_at"))
    return lobby


@transaction.atomic
def set_lobby_ready(lobby_id, player, is_ready):
    lobby = Lobby.objects.select_for_update().get(pk=lobby_id)
    if lobby.status != Lobby.Status.WAITING:
        raise GameStateConflict("The lobby is not waiting.")
    member = LobbyPlayer.objects.get(lobby=lobby, player=player)
    member.is_ready = is_ready
    member.save(update_fields=("is_ready",))
    return lobby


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


@transaction.atomic
def prepare_rematch(match_id):
    """Create a pending rematch from the finished match's roster and settings."""
    original = Match.objects.get(pk=match_id)
    lobby = Lobby.objects.select_for_update().get(pk=original.lobby_id)
    original = Match.objects.select_for_update().get(pk=match_id)
    if original.status != Match.Status.FINISHED:
        raise ValidationError("Only a finished match can have a rematch.")
    if lobby.status not in (Lobby.Status.FINISHED, Lobby.Status.WAITING):
        raise ValidationError("The lobby is not available for a rematch.")
    if Match.objects.filter(lobby=lobby, status__in=(Match.Status.PENDING, Match.Status.IN_PROGRESS)).exists():
        raise ValidationError("The lobby already has an active or pending match.")
    previous_players = list(original.match_players.order_by("seat_number"))
    members = list(lobby.lobby_players.order_by("seat_number"))
    previous_roster = {(p.user_id, p.seat_number, p.color) for p in previous_players}
    current_roster = {(p.player_id, p.seat_number, p.color) for p in members}
    if not 2 <= len(previous_players) <= lobby.max_players or previous_roster != current_roster:
        raise ValidationError("The original players must still occupy the same seats in the lobby.")

    rematch = Match.objects.create(lobby=lobby, game_settings=deepcopy(original.game_settings))
    players = MatchPlayer.objects.bulk_create([
        MatchPlayer(match=rematch, user_id=p.user_id, seat_number=p.seat_number, color=p.color)
        for p in previous_players
    ])
    MatchToken.objects.bulk_create([
        MatchToken(player=player, token_number=number)
        for player in players for number in range(1, 5)
    ])
    lobby.lobby_players.update(is_ready=False)
    lobby.status = Lobby.Status.WAITING
    lobby.started_at = None
    lobby.closed_at = None
    lobby.save(update_fields=("status", "started_at", "closed_at"))
    return rematch


@transaction.atomic
def start_pending_rematch(match_id):
    """Start a prepared match after its existing lobby members confirm readiness."""
    match = Match.objects.get(pk=match_id)
    lobby = Lobby.objects.select_for_update().get(pk=match.lobby_id)
    match = Match.objects.select_for_update().get(pk=match_id)
    if lobby.status != Lobby.Status.WAITING or match.status != Match.Status.PENDING:
        raise ValidationError("The rematch is not waiting.")
    members = list(lobby.lobby_players.order_by("seat_number"))
    players = list(match.match_players.order_by("seat_number"))
    if len(players) < 2 or len(players) > lobby.max_players or {
        (p.user_id, p.seat_number, p.color) for p in players
    } != {(p.player_id, p.seat_number, p.color) for p in members}:
        raise ValidationError("The rematch roster has changed.")
    if any(not p.is_ready or p.connection_status != LobbyPlayer.ConnectionStatus.CONNECTED for p in members):
        raise ValidationError("Every player must be ready and connected.")
    now = timezone.now()
    match.current_turn = players[0]
    match.turn_number = 1
    match.status = Match.Status.IN_PROGRESS
    match.started_at = now
    match.version += 1
    MatchTurn.objects.create(match=match, player=players[0], turn_number=1)
    match.save(update_fields=("current_turn", "turn_number", "status", "started_at", "version"))
    lobby.status = Lobby.Status.PLAYING
    lobby.started_at = now
    lobby.save(update_fields=("status", "started_at"))
    return match


def bump_match_version(match_id):
    """Call inside the transaction that changes authoritative state."""
    if not connection.in_atomic_block:
        raise RuntimeError("Match version changes require an atomic transaction.")
    Match.objects.filter(pk=match_id).update(version=F("version") + 1)

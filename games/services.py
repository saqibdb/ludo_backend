from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from . import game_engine
from .models import Game, Room, RoomPlayer


def locked_room(room_id):
    try:
        return Room.objects.select_for_update().get(pk=room_id)
    except Room.DoesNotExist:
        raise NotFound("Room not found.")


def require_waiting(room):
    if room.status != Room.Status.WAITING or room.expires_at <= timezone.now():
        raise ValidationError("Room is no longer waiting.")


def membership(room, user):
    try:
        return RoomPlayer.objects.get(room=room, user=user)
    except RoomPlayer.DoesNotExist:
        raise NotFound("Room membership not found.")


@transaction.atomic
def create_room(user, max_players):
    room = Room.objects.create(host=user, max_players=max_players)
    RoomPlayer.objects.create(room=room, user=user)
    return room


@transaction.atomic
def join_room(user, code):
    try:
        room = Room.objects.select_for_update().get(code=code.upper())
    except Room.DoesNotExist:
        raise NotFound("Room not found.")
    require_waiting(room)
    if RoomPlayer.objects.filter(room=room, user=user).exists():
        raise ValidationError("Already in this room.")
    if room.players.count() >= room.max_players:
        raise ValidationError("Room is full.")
    RoomPlayer.objects.create(room=room, user=user)
    return room


@transaction.atomic
def leave_room(user, room_id):
    room = locked_room(room_id)
    require_waiting(room)
    membership(room, user).delete()
    if room.host_id == user.pk:
        successor = room.players.first()
        if successor:
            room.host_id = successor.user_id
        else:
            room.host_id = None
            room.status = Room.Status.CANCELLED
        room.save(update_fields=["host", "status"])
    return room


@transaction.atomic
def set_ready(user, room_id, ready):
    room = locked_room(room_id)
    require_waiting(room)
    player = membership(room, user)
    player.ready = ready
    player.save(update_fields=["ready"])
    return room


@transaction.atomic
def start_room(user, room_id):
    room = locked_room(room_id)
    require_waiting(room)
    if room.host_id != user.pk:
        raise ValidationError("Only the host can start the room.")
    players = list(room.players.all())
    if len(players) < 2 or not all(p.ready for p in players):
        raise ValidationError("At least two ready players are required, and everyone must be ready.")
    colours = ("red", "green", "yellow", "blue")
    state = game_engine.initialize([
        {"id": player.user_id, "colour": colours[i]} for i, player in enumerate(players)
    ])
    Game.objects.create(room=room, state=state)
    room.status = Room.Status.STARTED
    room.save(update_fields=["status"])
    return room


@transaction.atomic
def cancel_room(user, room_id):
    room = locked_room(room_id)
    require_waiting(room)
    if room.host_id != user.pk:
        raise ValidationError("Only the host can cancel the room.")
    room.status = Room.Status.CANCELLED
    room.save(update_fields=["status"])
    return room

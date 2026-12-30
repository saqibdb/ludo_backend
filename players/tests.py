from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Color, Lobby, LobbyPlayer, Match, MatchPlayer, MatchToken, MatchTurn, Player
from .services import initialize_match, join_lobby


class MultiplayerModelTests(TestCase):
    def setUp(self):
        self.players = [Player.objects.create(username=f"Player {i}", deviceid=f"device-{i}") for i in range(4)]
        self.lobby = Lobby.objects.create(host=self.players[0], max_players=2)

    def member(self, player, seat, color):
        return LobbyPlayer.objects.create(
            lobby=self.lobby, player=player, seat_number=seat, color=color,
            is_ready=True, connection_status=LobbyPlayer.ConnectionStatus.CONNECTED,
        )

    def assert_integrity_error(self, operation):
        with self.assertRaises(IntegrityError), transaction.atomic():
            operation()

    def test_duplicate_lobby_membership_seat_and_color(self):
        self.member(self.players[0], 1, Color.RED)
        self.assert_integrity_error(lambda: self.member(self.players[0], 2, Color.GREEN))
        self.assert_integrity_error(lambda: self.member(self.players[1], 1, Color.GREEN))
        self.assert_integrity_error(lambda: self.member(self.players[1], 2, Color.RED))

    def test_join_capacity(self):
        join_lobby(self.lobby.pk, self.players[0])
        join_lobby(self.lobby.pk, self.players[1])
        with self.assertRaises(ValidationError):
            join_lobby(self.lobby.pk, self.players[2])

    def test_invalid_token_position_and_duplicate_number(self):
        match = Match.objects.create(lobby=self.lobby)
        participant = MatchPlayer.objects.create(match=match, user=self.players[0], seat_number=1, color=Color.RED)
        MatchToken.objects.create(player=participant, token_number=1)
        self.assert_integrity_error(lambda: MatchToken.objects.create(player=participant, token_number=1))
        self.assert_integrity_error(lambda: MatchToken.objects.create(player=participant, token_number=2, position=58))
        token = MatchToken(player=participant, token_number=2, position=12, status=MatchToken.Status.FINISHED)
        with self.assertRaises(ValidationError):
            token.full_clean()

    def test_invalid_dice_and_active_turn_constraint(self):
        match = Match.objects.create(lobby=self.lobby)
        participant = MatchPlayer.objects.create(match=match, user=self.players[0], seat_number=1, color=Color.RED)
        self.assert_integrity_error(lambda: MatchTurn.objects.create(match=match, player=participant, turn_number=1, dice_value=7))
        MatchTurn.objects.create(match=match, player=participant, turn_number=1)
        self.assert_integrity_error(lambda: MatchTurn.objects.create(match=match, player=participant, turn_number=2))

    def test_initialize_copies_settings_and_creates_tokens(self):
        self.member(self.players[0], 1, Color.RED)
        self.member(self.players[1], 2, Color.GREEN)
        self.lobby.settings = {"turn_timeout": 45}
        self.lobby.save(update_fields=("settings",))
        match = initialize_match(self.lobby.pk)
        self.assertEqual(match.status, Match.Status.IN_PROGRESS)
        self.assertEqual(match.current_turn.seat_number, 1)
        self.assertEqual(match.turns.count(), 1)
        self.assertEqual(MatchToken.objects.filter(player__match=match, position=-1, status=MatchToken.Status.IN_BASE).count(), 8)
        self.lobby.settings = {"turn_timeout": 90}
        self.lobby.save(update_fields=("settings",))
        match.refresh_from_db()
        self.assertEqual(match.game_settings["turn_timeout"], 45)
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)

    def test_initialize_requires_full_ready_connected_lobby(self):
        member = self.member(self.players[0], 1, Color.RED)
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)
        second = self.member(self.players[1], 2, Color.GREEN)
        second.is_ready = False
        second.save(update_fields=("is_ready",))
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)
        second.is_ready = True
        second.connection_status = LobbyPlayer.ConnectionStatus.DISCONNECTED
        second.save(update_fields=("is_ready", "connection_status"))
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)
        self.assertFalse(Match.objects.exists())

    def test_lobby_can_have_multiple_matches(self):
        Match.objects.create(lobby=self.lobby, status=Match.Status.FINISHED)
        Match.objects.create(lobby=self.lobby, status=Match.Status.FINISHED)
        self.assertEqual(self.lobby.matches.count(), 2)

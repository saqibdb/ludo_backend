from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import Lobby, LobbyPlayer, Match, MatchToken, Player
from .services import create_lobby, initialize_match, join_lobby, prepare_rematch, start_pending_rematch


class MatchLifecycleTests(TestCase):
    def setUp(self):
        self.host = Player.objects.create(username="Host", deviceid="host")
        self.other = Player.objects.create(username="Other", deviceid="other")
        self.lobby = create_lobby(self.host, Lobby.LobbyType.PUBLIC, 2, {"turn_timeout": 45})

    def ready_pair(self):
        join_lobby(self.lobby.pk, self.other)
        LobbyPlayer.objects.filter(lobby=self.lobby).update(is_ready=True)

    def finish_match(self):
        self.ready_pair()
        match = initialize_match(self.lobby.pk)
        Match.objects.filter(pk=match.pk).update(status=Match.Status.FINISHED)
        Lobby.objects.filter(pk=self.lobby.pk).update(status=Lobby.Status.FINISHED)
        match.refresh_from_db()
        return match

    def test_initialization_requires_ready_participants(self):
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)
        join_lobby(self.lobby.pk, self.other)
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)
        self.assertFalse(Match.objects.filter(lobby=self.lobby).exists())
        LobbyPlayer.objects.filter(lobby=self.lobby).update(is_ready=True)
        match = initialize_match(self.lobby.pk)
        self.assertEqual(match.current_turn.user_id, self.host.pk)
        self.assertEqual(match.turns.get().turn_number, 1)
        self.assertEqual(MatchToken.objects.filter(player__match=match, position=-1).count(), 8)
        with self.assertRaises(ValidationError):
            initialize_match(self.lobby.pk)

    def test_unfinished_match_cannot_be_rematched(self):
        self.ready_pair()
        match = initialize_match(self.lobby.pk)
        with self.assertRaises(ValidationError):
            prepare_rematch(match.pk)
        self.assertEqual(self.lobby.matches.count(), 1)

    def test_rematch_keeps_original_roster_and_settings(self):
        original = self.finish_match()
        original_player_ids = set(original.match_players.values_list("id", flat=True))
        Lobby.objects.filter(pk=self.lobby.pk).update(settings={"turn_timeout": 90})
        rematch = prepare_rematch(original.pk)
        self.assertEqual(rematch.game_settings, original.game_settings)
        self.assertEqual(rematch.game_settings["turn_timeout"], 45)
        self.assertTrue(original_player_ids.isdisjoint(rematch.match_players.values_list("id", flat=True)))
        self.assertEqual(MatchToken.objects.filter(player__match=rematch).count(), 8)
        self.assertFalse(self.lobby.lobby_players.filter(is_ready=True).exists())
        self.assertEqual(original.turns.count(), 1)
        self.assertEqual(original.match_players.count(), 2)

    def test_duplicate_rematch_and_start_before_confirmation(self):
        original = self.finish_match()
        rematch = prepare_rematch(original.pk)
        with self.assertRaises(ValidationError):
            prepare_rematch(original.pk)
        with self.assertRaises(ValidationError):
            start_pending_rematch(rematch.pk)
        self.lobby.lobby_players.update(is_ready=True)
        started = start_pending_rematch(rematch.pk)
        self.assertEqual(started.status, Match.Status.IN_PROGRESS)
        self.assertEqual(started.turns.count(), 1)
        with self.assertRaises(ValidationError):
            start_pending_rematch(rematch.pk)

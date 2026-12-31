from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Lobby, LobbyPlayer, Match, MatchToken, Player
from .services import create_lobby, initialize_match, join_lobby, prepare_rematch


class LifecycleAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.host = Player.objects.create(username="Host", deviceid="host")
        self.other = Player.objects.create(username="Other", deviceid="other")
        self.lobby = create_lobby(self.host, Lobby.LobbyType.PUBLIC, 4, {"turn_timeout": 45})

    def settings_url(self):
        return reverse("lobby-settings", kwargs={"lobby_id": self.lobby.pk})

    def start_url(self):
        return reverse("lobby-start", kwargs={"lobby_id": self.lobby.pk})

    def rematch_url(self, match):
        return reverse("match-rematch", kwargs={"match_id": match.pk})

    def ready_pair(self):
        Lobby.objects.filter(pk=self.lobby.pk).update(max_players=2)
        join_lobby(self.lobby.pk, self.other)
        LobbyPlayer.objects.filter(lobby=self.lobby).update(is_ready=True)

    def finish_match(self):
        self.ready_pair()
        match = initialize_match(self.lobby.pk)
        Match.objects.filter(pk=match.pk).update(status=Match.Status.FINISHED)
        Lobby.objects.filter(pk=self.lobby.pk).update(status=Lobby.Status.FINISHED)
        match.refresh_from_db()
        return match

    def test_partial_settings_update(self):
        response = self.client.patch(self.settings_url(), {
            "player_id": self.host.pk, "settings": {"turn_timeout": 60},
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.settings["turn_timeout"], 60)
        self.assertEqual(self.lobby.settings["disconnect_timeout"], 120)

    def test_invalid_settings_and_player_reference(self):
        for body in (
            {"player_id": self.host.pk, "settings": {"turn_timeout": 0}},
            {"player_id": self.host.pk, "max_players": 5},
            {"player_id": 999999, "max_players": 3},
            {"max_players": 3},
        ):
            with self.subTest(body=body):
                response = self.client.patch(self.settings_url(), body, format="json")
                self.assertEqual(response.status_code, 400, response.data)
        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.max_players, 4)
        self.assertEqual(self.lobby.settings["turn_timeout"], 45)

    def test_settings_rejected_after_start(self):
        self.ready_pair()
        initialize_match(self.lobby.pk)
        response = self.client.patch(self.settings_url(), {
            "player_id": self.host.pk, "settings": {"turn_timeout": 60},
        }, format="json")
        self.assertEqual(response.status_code, 409, response.data)
        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.settings["turn_timeout"], 45)

    def test_capacity_cannot_be_reduced_below_membership(self):
        join_lobby(self.lobby.pk, self.other)
        third = Player.objects.create(username="Third", deviceid="third")
        join_lobby(self.lobby.pk, third)
        response = self.client.patch(self.settings_url(), {
            "player_id": self.host.pk, "max_players": 2,
        }, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertLess(response.status_code, 500)
        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.max_players, 4)

    def test_start_with_ready_players(self):
        self.ready_pair()
        response = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.status, Lobby.Status.PLAYING)
        match = self.lobby.matches.get()
        self.assertEqual(match.status, Match.Status.IN_PROGRESS)
        self.assertEqual(match.game_settings["turn_timeout"], 45)
        self.assertEqual(match.turns.get().turn_number, 1)
        self.assertEqual(MatchToken.objects.filter(player__match=match, position=-1).count(), 8)

    def test_start_requires_two_ready_players(self):
        response = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertLess(response.status_code, 500)
        join_lobby(self.lobby.pk, self.other)
        response = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertLess(response.status_code, 500)
        self.assertFalse(self.lobby.matches.exists())

    def test_start_cannot_create_a_second_active_match(self):
        self.ready_pair()
        first = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        duplicate = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertEqual(duplicate.status_code, 409, duplicate.data)
        self.assertEqual(self.lobby.matches.count(), 1)

    def test_rematch_preserves_roster_and_settings(self):
        original = self.finish_match()
        roster = set(original.match_players.values_list("user_id", "seat_number", "color"))
        response = self.client.post(self.rematch_url(original), {"player_id": self.host.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        rematch = Match.objects.exclude(pk=original.pk).get(lobby=self.lobby)
        self.assertEqual(rematch.status, Match.Status.PENDING)
        self.assertEqual(rematch.game_settings, original.game_settings)
        self.assertEqual(set(rematch.match_players.values_list("user_id", "seat_number", "color")), roster)
        self.assertEqual(MatchToken.objects.filter(player__match=rematch, position=-1).count(), 8)
        original.refresh_from_db()
        self.assertEqual(original.status, Match.Status.FINISHED)

    def test_pending_rematch_starts_after_confirmation(self):
        original = self.finish_match()
        rematch = prepare_rematch(original.pk)
        LobbyPlayer.objects.filter(lobby=self.lobby).update(is_ready=True)
        response = self.client.post(self.start_url(), {"player_id": self.host.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        rematch.refresh_from_db()
        self.assertEqual(rematch.status, Match.Status.IN_PROGRESS)
        self.assertEqual(rematch.turns.count(), 1)
        self.assertEqual(self.lobby.matches.count(), 2)

    def test_unfinished_and_duplicate_rematches_are_rejected(self):
        self.ready_pair()
        original = initialize_match(self.lobby.pk)
        response = self.client.post(self.rematch_url(original), {"player_id": self.host.pk}, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertLess(response.status_code, 500)
        Match.objects.filter(pk=original.pk).update(status=Match.Status.FINISHED)
        Lobby.objects.filter(pk=self.lobby.pk).update(status=Lobby.Status.FINISHED)
        response = self.client.post(self.rematch_url(original), {"player_id": self.host.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        response = self.client.post(self.rematch_url(original), {"player_id": self.host.pk}, format="json")
        self.assertGreaterEqual(response.status_code, 400)
        self.assertLess(response.status_code, 500)
        self.assertEqual(self.lobby.matches.count(), 2)

    def test_start_and_rematch_require_valid_player_reference(self):
        original = self.finish_match()
        for url in (self.start_url(), self.rematch_url(original)):
            for body in ({}, {"player_id": 999999}):
                with self.subTest(url=url, body=body):
                    response = self.client.post(url, body, format="json")
                    self.assertEqual(response.status_code, 400, response.data)
    
    def test_non_host_cannot_update_settings(self):
        response = self.client.patch(
            self.settings_url(),
            {
                "player_id": self.other.pk,
                "settings": {"turn_timeout": 60},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.settings["turn_timeout"], 45)
    
    def test_non_host_cannot_start_match(self):
        self.ready_pair()

        response = self.client.post(
            self.start_url(),
            {"player_id": self.other.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.lobby.matches.exists())

        self.lobby.refresh_from_db()
        self.assertEqual(self.lobby.status, Lobby.Status.WAITING)
    
    def test_non_participant_cannot_request_rematch(self):
        original = self.finish_match()

        outsider = Player.objects.create(
            username="Outsider",
            deviceid="outsider",
        )

        response = self.client.post(
            self.rematch_url(original),
            {"player_id": outsider.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.lobby.matches.count(), 1)


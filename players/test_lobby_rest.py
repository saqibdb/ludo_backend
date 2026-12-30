from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import Lobby, LobbyPlayer, Match, MatchMove, MatchToken, Player
from .services import create_lobby, initialize_match, join_lobby, prepare_rematch, start_pending_rematch


class LobbyRESTTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.host = Player.objects.create(username="Host", deviceid="host")
        self.other = Player.objects.create(username="Other", deviceid="other")

    def create(self, lobby_type="PUBLIC"):
        return self.client.post(reverse("lobby-create"), {
            "player_id": self.host.pk, "lobby_type": lobby_type, "max_players": 2,
            "settings": {"turn_timeout": 45},
        }, format="json")

    def test_create_and_invalid_player(self):
        response = self.create()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["success"])
        lobby = Lobby.objects.get(pk=response.data["data"]["id"])
        member = lobby.lobby_players.get()
        self.assertEqual((member.seat_number, member.color, member.is_ready), (0, "RED", True))
        self.assertEqual(member.connection_status, LobbyPlayer.ConnectionStatus.CONNECTED)
        response = self.client.post(reverse("lobby-create"), {
            "player_id": 999999, "lobby_type": "PUBLIC", "max_players": 2,
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["success"])

    def test_public_listing_excludes_private_and_full_lobbies(self):
        public = create_lobby(self.host, Lobby.LobbyType.PUBLIC, 2, {}).pk
        create_lobby(self.host, Lobby.LobbyType.PRIVATE, 2, {})
        full = create_lobby(self.host, Lobby.LobbyType.PUBLIC, 2, {}).pk
        join_lobby(full, self.other)
        response = self.client.get(reverse("lobby-public"), {"player_id": self.host.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["data"]], [str(public)])

    def test_rematch_preserves_original_and_requires_new_readiness(self):
        lobby_id = create_lobby(self.host, Lobby.LobbyType.PUBLIC, 2, {"turn_timeout": 45}).pk
        join_lobby(lobby_id, self.other)
        LobbyPlayer.objects.filter(lobby_id=lobby_id).update(is_ready=True)
        original = initialize_match(lobby_id)
        player = original.match_players.order_by("seat_number").first()
        turn = original.turns.get()
        token = player.tokens.get(token_number=1)
        move = MatchMove.objects.create(
            match=original, player=player, turn=turn, token=token, move_number=1,
            dice_value=6, from_position=-1, to_position=0, move_type=MatchMove.MoveType.ENTER_FROM_BASE,
        )
        Match.objects.filter(pk=original.pk).update(status=Match.Status.FINISHED)
        Lobby.objects.filter(pk=lobby_id).update(status=Lobby.Status.FINISHED, settings={"turn_timeout": 90})
        rematch = prepare_rematch(original.pk)
        self.assertNotEqual(rematch.pk, original.pk)
        self.assertEqual(rematch.status, Match.Status.PENDING)
        self.assertEqual(rematch.game_settings["turn_timeout"], 45)
        self.assertEqual(MatchToken.objects.filter(player__match=rematch, position=-1).count(), 8)
        self.assertTrue(MatchMove.objects.filter(pk=move.pk, match=original).exists())
        with self.assertRaises(ValidationError):
            start_pending_rematch(rematch.pk)
        with self.assertRaises(ValidationError):
            prepare_rematch(original.pk)
        LobbyPlayer.objects.filter(lobby_id=lobby_id).update(is_ready=True)
        started = start_pending_rematch(rematch.pk)
        self.assertEqual(started.status, Match.Status.IN_PROGRESS)
        original.refresh_from_db()
        self.assertEqual(original.status, Match.Status.FINISHED)
        self.assertEqual(original.moves.count(), 1)

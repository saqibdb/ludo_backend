from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Game, Room


class RoomAPITests(APITestCase):
    def setUp(self):
        users = get_user_model().objects
        self.host = users.create(email="host@example.com")
        self.guest = users.create(email="guest@example.com")
        self.other = users.create(email="other@example.com")
        self.client.force_authenticate(self.host)
        response = self.client.post("/api/rooms/", {"max_players": 2}, format="json")
        self.assertEqual(response.status_code, 201)
        self.room_id = response.data["id"]
        self.code = response.data["code"]

    def join(self, user):
        self.client.force_authenticate(user)
        return self.client.post("/api/rooms/join/", {"code": self.code}, format="json")

    def action(self, action):
        return self.client.post(f"/api/rooms/{self.room_id}/{action}/", {}, format="json")

    def test_full_room_and_start(self):
        self.assertEqual(self.join(self.guest).status_code, 200)
        self.assertEqual(self.join(self.other).status_code, 400)
        self.client.force_authenticate(self.host)
        self.assertEqual(self.action("ready").status_code, 200)
        self.assertEqual(self.action("start").status_code, 400)
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.action("ready").status_code, 200)
        self.assertEqual(self.action("start").status_code, 400)
        self.client.force_authenticate(self.host)
        self.assertEqual(self.action("start").status_code, 200)
        self.assertEqual(Game.objects.get(room_id=self.room_id).state["current_player_id"], self.host.pk)
        self.assertEqual(self.action("start").status_code, 400)

    def test_host_leaves(self):
        self.assertEqual(self.join(self.guest).status_code, 200)
        self.client.force_authenticate(self.host)
        self.assertEqual(self.action("leave").status_code, 200)
        room = Room.objects.get(pk=self.room_id)
        self.assertEqual(room.host_id, self.guest.pk)
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.action("leave").status_code, 200)
        room.refresh_from_db()
        self.assertEqual(room.status, Room.Status.CANCELLED)

    def test_ready_and_cancel(self):
        self.assertEqual(self.action("ready").status_code, 200)
        self.assertEqual(self.action("unready").status_code, 200)
        self.assertEqual(self.action("cancel").status_code, 200)
        self.assertEqual(self.join(self.guest).status_code, 400)

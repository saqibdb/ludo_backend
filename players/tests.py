from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase


class PlayerProfileTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create(email="player@example.com")
        self.client.force_authenticate(self.user)

    def test_profile_update_and_stats(self):
        response = self.client.get("/api/player/profile/")
        self.assertEqual(response.status_code, 200)
        response = self.client.patch("/api/player/profile/", {"username": "DicePlayer", "avatar": "fox"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], "DicePlayer")
        response = self.client.get("/api/player/stats/")
        self.assertEqual(response.data["games_played"], 0)

    def test_public_profile_omits_email(self):
        self.client.get("/api/player/profile/")
        response = self.client.get(f"/api/player/{self.user.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("email", response.data)

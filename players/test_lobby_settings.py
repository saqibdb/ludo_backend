from django.core.exceptions import ValidationError
from django.test import TestCase

from .lobby_serializers import LobbySettingsSerializer
from .models import Player
from .services import merge_game_settings


class LobbySettingsValidationTests(TestCase):
    def setUp(self):
        self.player = Player.objects.create(username="Host", deviceid="test")

    def test_partial_configuration(self):
        serializer = LobbySettingsSerializer(data={
            "player_id": self.player.pk, "max_players": 3, "settings": {"turn_timeout": 45},
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["settings"], {"turn_timeout": 45})

    def test_invalid_configuration_values(self):
        for changes in (
            {"max_players": 5}, {"lobby_type": "UNKNOWN"},
            {"settings": {"turn_timeout": 0}}, {"settings": {"unknown": True}},
            {"settings": {"safe_squares": [52]}},
        ):
            with self.subTest(changes=changes):
                serializer = LobbySettingsSerializer(data={"player_id": self.player.pk, **changes})
                self.assertFalse(serializer.is_valid())

    def test_merge_preserves_other_values_and_does_not_mutate_input(self):
        current = {"turn_timeout": 30, "safe_squares": [0, 8]}
        result = merge_game_settings(current, {"turn_timeout": 45})
        result["safe_squares"].append(13)
        self.assertEqual(current["safe_squares"], [0, 8])
        self.assertEqual(result["turn_timeout"], 45)
        self.assertEqual(result["disconnect_timeout"], 120)
        with self.assertRaises(ValidationError):
            merge_game_settings(current, {"unsupported": 1})

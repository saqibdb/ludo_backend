from unittest import TestCase

from games.game_engine import RuleError, initialize, legal_moves, move, roll


class GameEngineTests(TestCase):
    def setUp(self):
        self.state = initialize([
            {"id": 1, "colour": "red"}, {"id": 2, "colour": "green"}
        ])

    def roll_value(self, value):
        return roll(self.state, roll_die=lambda low, high: value)

    def test_six_opens_token_and_grants_extra_roll(self):
        self.roll_value(6)
        self.assertEqual(legal_moves(self.state), [0, 1, 2, 3])
        move(self.state, 0)
        self.assertEqual(self.state["players"][0]["tokens"][0], 0)
        self.assertEqual(self.state["current_player_id"], 1)

    def test_no_move_advances_turn(self):
        self.roll_value(3)
        self.assertEqual(self.state["current_player_id"], 2)
        self.assertIsNone(self.state["dice"])

    def test_invalid_move_and_repeat_roll(self):
        self.roll_value(6)
        with self.assertRaises(RuleError):
            self.roll_value(2)
        with self.assertRaises(RuleError):
            move(self.state, 8)

    def test_capture(self):
        self.state["players"][0]["tokens"][0] = 10
        self.state["players"][1]["tokens"][0] = 1
        self.roll_value(4)
        self.assertEqual(move(self.state, 0), [{"player_id": 2, "token_index": 0}])
        self.assertEqual(self.state["players"][1]["tokens"][0], -1)
        self.assertEqual(self.state["current_player_id"], 1)

    def test_safe_square(self):
        self.state["players"][0]["tokens"][0] = 10
        self.state["players"][1]["tokens"][0] = 0
        self.roll_value(3)
        self.assertEqual(move(self.state, 0), [])
        self.assertEqual(self.state["players"][1]["tokens"][0], 0)

    def test_exact_finish_and_winner(self):
        self.state["players"][0]["tokens"] = [55, 55, 55, 53]
        self.roll_value(2)
        self.assertEqual(legal_moves(self.state), [3])
        move(self.state, 3)
        self.assertEqual(self.state["winner"], 1)
        self.assertEqual(self.state["status"], "finished")

    def test_overshoot_is_illegal(self):
        self.state["players"][0]["tokens"] = [54, 55, 55, 55]
        self.roll_value(2)
        self.assertEqual(self.state["current_player_id"], 2)

"""Pure Ludo rules. Positions are distances along each player's route.

- -1 denotes the yard, 0 the starting square and 55 the final home square.
- The first 51 positions (0..50) are on the shared ring of 52 squares.
- Positions 51..55 form the private home lane.
"""

from dataclasses import dataclass
from random import randint


@dataclass(frozen=True)
class Rules:
    starts: tuple = (0, 13, 26, 39)
    safe_squares: frozenset = frozenset((0, 8, 13, 21, 26, 34, 39, 47))
    ring_size: int = 52
    shared_length: int = 51
    finish: int = 55
    tokens: int = 4
    capture_extra_turn: bool = True
    finish_extra_turn: bool = True


DEFAULT_RULES = Rules()


class RuleError(ValueError):
    """An action is not legal in the current game."""


def initialize(players, rules=DEFAULT_RULES):
    """Create a JSON serializable game. Players have id and colour fields."""
    if not 2 <= len(players) <= len(rules.starts):
        raise RuleError("A game needs two to four players.")
    if len({p["id"] for p in players}) != len(players):
        raise RuleError("Players must be distinct.")
    return {
        "status": "playing",
        "players": [
            {"id": p["id"], "colour": p["colour"], "start": rules.starts[i],
             "tokens": [-1] * rules.tokens}
            for i, p in enumerate(players)
        ],
        "current_player_id": players[0]["id"],
        "turn": 1,
        "dice": None,
        "winner": None,
        "history": [],
    }


def destination(position, dice, rules=DEFAULT_RULES):
    if position == -1:
        return 0 if dice == 6 else None
    target = position + dice
    return target if target <= rules.finish else None


def legal_moves(state, rules=DEFAULT_RULES):
    if state["status"] != "playing" or state["dice"] is None:
        return []
    player = next(p for p in state["players"] if p["id"] == state["current_player_id"])
    return [
        i for i, position in enumerate(player["tokens"])
        if destination(position, state["dice"], rules) is not None
    ]


def _advance(state):
    ids = [p["id"] for p in state["players"]]
    state["current_player_id"] = ids[(ids.index(state["current_player_id"]) + 1) % len(ids)]
    state["turn"] += 1


def roll(state, rules=DEFAULT_RULES, *, roll_die=randint):
    """Roll once, advancing the turn immediately when no move is available."""
    if state["status"] != "playing" or state["dice"] is not None:
        raise RuleError("A roll is not available.")
    dice = roll_die(1, 6)
    if not 1 <= dice <= 6:
        raise RuleError("Invalid dice result.")
    state["dice"] = dice
    state["history"].append({"event": "dice_rolled", "player_id": state["current_player_id"], "dice": dice})
    if not legal_moves(state, rules):
        state["dice"] = None
        _advance(state)
    return dice


def move(state, token_index, rules=DEFAULT_RULES):
    """Apply a legal move for the current player and return capture information."""
    if token_index not in legal_moves(state, rules):
        raise RuleError("This token cannot move.")
    player = next(p for p in state["players"] if p["id"] == state["current_player_id"])
    dice = state["dice"]
    origin = player["tokens"][token_index]
    target = destination(origin, dice, rules)
    player["tokens"][token_index] = target
    captured = []
    if target < rules.shared_length:
        square = (player["start"] + target) % rules.ring_size
        if square not in rules.safe_squares:
            for opponent in state["players"]:
                if opponent["id"] == player["id"]:
                    continue
                for i, position in enumerate(opponent["tokens"]):
                    if 0 <= position < rules.shared_length and (opponent["start"] + position) % rules.ring_size == square:
                        opponent["tokens"][i] = -1
                        captured.append({"player_id": opponent["id"], "token_index": i})
    state["history"].append({
        "event": "piece_moved", "player_id": player["id"], "token_index": token_index,
        "from": origin, "to": target, "captured": captured,
    })
    state["dice"] = None
    if all(position == rules.finish for position in player["tokens"]):
        state["status"] = "finished"
        state["winner"] = player["id"]
    elif not (dice == 6 or (captured and rules.capture_extra_turn) or
              (target == rules.finish and rules.finish_extra_turn)):
        _advance(state)
    return captured

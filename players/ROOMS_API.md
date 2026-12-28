# Player and room APIs

The endpoints use the project's existing authenticated user identity. Existing
account endpoints remain under `/api/auth/`.

## Players

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/player/profile/` | Retrieve or create your player profile |
| PATCH | `/api/player/profile/` | Update username and avatar |
| GET | `/api/player/stats/` | Retrieve your game counts |
| GET | `/api/player/{player_id}/` | Retrieve an existing public profile |

Example PATCH body

```json
{"username": "DicePlayer", "avatar": "fox"}
```

Profiles contain the user ID, username, avatar, date joined and game counts.
Profiles are created on first access. Public responses exclude email.
Statistics currently start at zero. Updating them on game completion requires
the game completion workflow.

## Rooms

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/rooms/` | Create a waiting room |
| GET | `/api/rooms/{room_id}/` | Retrieve room details |
| POST | `/api/rooms/join/` | Join using a room code |
| GET | `/api/rooms/{room_id}/players/` | List room players |
| POST | `/api/rooms/{room_id}/ready/` | Mark ready |
| POST | `/api/rooms/{room_id}/unready/` | Mark not ready |
| POST | `/api/rooms/{room_id}/leave/` | Leave a waiting room |
| POST | `/api/rooms/{room_id}/start/` | Start a ready room as host |
| POST | `/api/rooms/{room_id}/cancel/` | Cancel a waiting room as host |

Create with `{"max_players": 4}` and join with `{"code": "A1B2C3D4"}`.
Other room actions accept an empty JSON object. Responses include the room ID,
code, host ID, capacity, status, timestamps and player readiness.

Waiting rooms expire after 24 hours. When the host leaves, the earliest
remaining player becomes host. An empty room is cancelled. Starting creates
a game record with the initial state from the Ludo rules engine.

Invalid operations return HTTP 400 with validation details. Missing rooms
and memberships can return HTTP 404. Room operations use database
transactions and row locks on databases that support them.

## Setup

Apply the new migrations with `python manage.py migrate` against your
intended development database. No database reset is required.

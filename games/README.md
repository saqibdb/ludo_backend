# Ludo rules engine

The engine in `game_engine.py` operates on a JSON serializable dictionary.
Call `initialize` with two to four players, then `roll` and `move`.
`legal_moves` returns token indices for the current player. A roll with no
legal move advances the turn automatically.

## Board assumptions

No Flutter board definition was found in this repository. The default rules
assume a 52 square shared ring with starting offsets of 0, 13, 26 and 39.
Each token uses a relative position of -1 for the yard, 0 through 50 for the
shared route, and 51 through 55 for the private home lane. A six enters a token
at position 0. Finishing requires an exact roll.

The default safe squares are 0, 8, 13, 21, 26, 34, 39 and 47. Landing on an
opponent on any other shared square captures all opposing tokens there.
Rolling a six, capturing, or reaching home grants another roll. The first
player to finish all tokens wins.

Pass a `Rules` instance to each engine function to customize the route and
extra turn settings. Confirm the coordinate mapping and rules with the
Flutter implementation before integrating.

## Scope

This module contains game mechanics only. It has no Django persistence,
room endpoints, WebSocket transport, or account integration. Callers must
provide the surrounding application behavior before using it in a multiplayer
service.

Run the game mechanics tests with `python3 -m unittest games.test_game_engine`.

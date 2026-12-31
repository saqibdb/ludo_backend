from drf_spectacular.utils import OpenApiExample, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from django.db.models import Count, F
from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from .api_responses import ResponseFormatMixin, success_response
from .lobby_serializers import (
    LobbyCreateSerializer, LobbyDetailSerializer, LobbyJoinSerializer, LobbyReadySerializer,
    PlayerReferenceSerializer, PublicLobbySerializer,LobbySettingsSerializer,
)
from .models import Lobby, Match
from .openapi import PAGINATION_QUERY, PLAYER_QUERY, envelope, error_responses
from .services import (
    create_lobby,
    join_lobby,
    leave_lobby,
    set_lobby_ready,
    merge_game_settings,
    initialize_match,
    start_pending_rematch,
    GameStateConflict,
)
from .match_serializers import MatchSnapshotSerializer





class LobbyPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return success_response(data, "Public lobbies retrieved successfully.", pagination={
            "count": self.page.paginator.count, "next": self.get_next_link(),
            "previous": self.get_previous_link(),
        })


class LobbyCreateView(ResponseFormatMixin, APIView):
    @extend_schema(
        request=LobbyCreateSerializer,
        responses={
            201: envelope("LobbyCreateResponse", LobbyDetailSerializer()),
            **error_responses(400, 500),
        },
        examples=[
            OpenApiExample(
                "Create a public lobby",
                value={
                    "player_id": 1,
                    "lobby_type": "PUBLIC",
                    "max_players": 4,
                    "settings": {"turn_timeout": 30, "disconnect_timeout": 120},
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        serializer = LobbyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lobby = create_lobby(**serializer.validated_data)
        return success_response(LobbyDetailSerializer(lobby).data, "Lobby created successfully.",
                                status_code=status.HTTP_201_CREATED)


class PublicLobbyListView(ResponseFormatMixin, APIView):
    @extend_schema(
        parameters=[PLAYER_QUERY, *PAGINATION_QUERY],
        responses={200: envelope("PublicLobbyListResponse", PublicLobbySerializer(many=True), paginated=True),
                   **error_responses(400, 404, 500)},
    )
    def get(self, request):
        player = PlayerReferenceSerializer(data=request.query_params)
        player.is_valid(raise_exception=True)
        lobbies = (
            Lobby.objects.filter(status=Lobby.Status.WAITING, lobby_type=Lobby.LobbyType.PUBLIC)
            .select_related("host")
            .annotate(current_player_count=Count("lobby_players"))
            .filter(current_player_count__lt=F("max_players"))
            .order_by("-created_at", "id")
        )
        paginator = LobbyPagination()
        page = paginator.paginate_queryset(lobbies, request, view=self)
        return paginator.get_paginated_response(PublicLobbySerializer(page, many=True).data)


class PublicLobbyDetailView(ResponseFormatMixin, APIView):
    @extend_schema(responses={
        200: envelope("LobbyDetailResponse", LobbyDetailSerializer()), **error_responses(404, 500),
    })
    def get(self, request, lobby_id):
        lobby = Lobby.objects.get(pk=lobby_id, lobby_type=Lobby.LobbyType.PUBLIC)
        return success_response(LobbyDetailSerializer(lobby).data, "Lobby retrieved successfully.")


class LobbyJoinView(ResponseFormatMixin, APIView):
    @extend_schema(request=LobbyJoinSerializer, responses={
        200: envelope("LobbyJoinResponse", LobbyDetailSerializer()), **error_responses(400, 404, 409, 500),
    })
    def post(self, request):
        serializer = LobbyJoinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lobby = Lobby.objects.get(lobby_code__iexact=serializer.validated_data["lobby_code"])
        join_lobby(lobby.pk, serializer.validated_data["player"])
        return success_response(LobbyDetailSerializer(lobby).data, "Player joined the lobby.")


class LobbyLeaveView(ResponseFormatMixin, APIView):
    @extend_schema(request=PlayerReferenceSerializer, responses={
        200: envelope("LobbyLeaveResponse", inline_serializer(
            name="LobbyLeaveResult",
            fields={"lobby_id": serializers.UUIDField(), "status": serializers.CharField(),
                    "host_id": serializers.IntegerField()},
        )), **error_responses(400, 404, 409, 500),
    })
    def post(self, request, lobby_id):
        serializer = PlayerReferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lobby = leave_lobby(lobby_id, serializer.validated_data["player"])
        return success_response({"lobby_id": str(lobby.pk), "status": lobby.status,
                                 "host_id": lobby.host_id}, "Player left the lobby.")


class LobbyReadyView(ResponseFormatMixin, APIView):
    @extend_schema(request=LobbyReadySerializer, responses={
        200: envelope("LobbyReadyResponse", LobbyDetailSerializer()), **error_responses(400, 404, 409, 500),
    })
    def post(self, request, lobby_id):
        serializer = LobbyReadySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lobby = set_lobby_ready(lobby_id, **serializer.validated_data)
        return success_response(LobbyDetailSerializer(lobby).data, "Readiness updated.")



class LobbyStartView(ResponseFormatMixin, APIView):
    @extend_schema(request=PlayerReferenceSerializer, responses={
        201: envelope("LobbyStartResponse", MatchSnapshotSerializer()), **error_responses(400, 403, 404, 409, 500),
    })
    def post(self, request, lobby_id):
        serializer = PlayerReferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        player = serializer.validated_data["player"]

        with transaction.atomic():
            lobby = Lobby.objects.select_for_update().get(pk=lobby_id)

            if lobby.host_id != player.pk:
                raise PermissionDenied("Only the lobby host can start the match.")

            if lobby.status != Lobby.Status.WAITING:
                raise GameStateConflict("The lobby is not waiting.")

            pending_match = (
                Match.objects.select_for_update()
                .filter(
                    lobby=lobby,
                    status=Match.Status.PENDING,
                )
                .first()
            )

            if pending_match:
                match = start_pending_rematch(pending_match.pk)
                message = "Rematch started successfully."
            else:
                match = initialize_match(lobby.pk)
                message = "Match started successfully."

        return success_response(
            MatchSnapshotSerializer(match).data,
            message,
            status_code=status.HTTP_201_CREATED,
        )

class LobbySettingsView(ResponseFormatMixin, APIView):
    @extend_schema(request=LobbySettingsSerializer, responses={
        200: envelope("LobbySettingsResponse", LobbyDetailSerializer()), **error_responses(400, 403, 404, 409, 500),
    }, examples=[OpenApiExample(
        "Update turn timeout", value={"player_id": 1, "settings": {"turn_timeout": 45}},
        request_only=True,
    )])
    def patch(self, request, lobby_id):
        serializer = LobbySettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        player = data["player"]

        with transaction.atomic():
            lobby = Lobby.objects.select_for_update().get(pk=lobby_id)

            if lobby.host_id != player.pk:
                raise PermissionDenied(
                    "Only the lobby host can update settings."
                )

            if lobby.status != Lobby.Status.WAITING:
                raise GameStateConflict(
                    "Settings can only be changed while waiting."
                )

            current_count = lobby.lobby_players.count()
            new_max_players = data.get(
                "max_players", lobby.max_players
            )

            if new_max_players < current_count:
                raise GameStateConflict(
                    "Maximum players cannot be lower than current membership."
                )

            if "lobby_type" in data:
                lobby.lobby_type = data["lobby_type"]

            if "max_players" in data:
                lobby.max_players = new_max_players

            if "settings" in data:
                lobby.settings = merge_game_settings(
                    lobby.settings, data["settings"]
                )

            lobby.save(
                update_fields=[
                    "lobby_type",
                    "max_players",
                    "settings",
                ]
            )

        return success_response(
            LobbyDetailSerializer(lobby).data,
            "Lobby settings updated successfully."
        )

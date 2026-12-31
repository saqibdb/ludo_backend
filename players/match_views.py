from django.db.models import Count, F
from drf_spectacular.utils import extend_schema
from rest_framework.views import APIView

from .api_responses import ResponseFormatMixin, success_response
from .lobby_serializers import PlayerReferenceSerializer
from .lobby_views import LobbyPagination
from .match_serializers import MatchHistorySerializer, MatchMoveSerializer, MatchSnapshotSerializer
from .models import Lobby, Match, MatchPlayer
from .openapi import PAGINATION_QUERY, PLAYER_QUERY, envelope, error_responses
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from .services import prepare_rematch




def public_match(match_id):
    return Match.objects.get(pk=match_id, lobby__lobby_type=Lobby.LobbyType.PUBLIC)


class PublicMatchDetailView(ResponseFormatMixin, APIView):
    @extend_schema(responses={
        200: envelope("MatchDetailResponse", MatchSnapshotSerializer()), **error_responses(404, 500),
    })
    def get(self, request, match_id):
        match = public_match(match_id)
        return success_response(MatchSnapshotSerializer(match).data, "Match retrieved successfully.")


class PublicMatchHistoryView(ResponseFormatMixin, APIView):
    @extend_schema(parameters=[PLAYER_QUERY, *PAGINATION_QUERY], responses={
        200: envelope("MatchHistoryResponse", MatchHistorySerializer(many=True), paginated=True),
        **error_responses(400, 404, 500),
    })
    def get(self, request):
        player = PlayerReferenceSerializer(data=request.query_params)
        player.is_valid(raise_exception=True)
        rows = (
            MatchPlayer.objects.filter(user=player.validated_data["player"], match__lobby__lobby_type=Lobby.LobbyType.PUBLIC)
            .select_related("match", "match__winner")
            .annotate(total_moves=Count("match__moves"))
            .order_by(F("match__started_at").desc(nulls_last=True), "-match_id")
        )
        paginator = LobbyPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return success_response(MatchHistorySerializer(page, many=True).data, "Match history retrieved successfully.",
                                pagination={"count": paginator.page.paginator.count,
                                            "next": paginator.get_next_link(), "previous": paginator.get_previous_link()})


class PublicMatchMovesView(ResponseFormatMixin, APIView):
    @extend_schema(parameters=PAGINATION_QUERY, responses={
        200: envelope("MatchMovesResponse", MatchMoveSerializer(many=True), paginated=True),
        **error_responses(404, 500),
    })
    def get(self, request, match_id):
        match = public_match(match_id)
        moves = match.moves.select_related("turn", "player__user", "token", "captured_token").order_by("move_number")
        paginator = LobbyPagination()
        page = paginator.paginate_queryset(moves, request, view=self)
        return success_response(MatchMoveSerializer(page, many=True).data, "Move history retrieved successfully.",
                                pagination={"count": paginator.page.paginator.count,
                                            "next": paginator.get_next_link(), "previous": paginator.get_previous_link()})


class MatchRematchView(ResponseFormatMixin, APIView):
    @extend_schema(request=PlayerReferenceSerializer, responses={
        201: envelope("MatchRematchResponse", MatchSnapshotSerializer()),
        **error_responses(400, 403, 404, 409, 500),
    })
    def post(self, request, match_id):
        serializer = PlayerReferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        player = serializer.validated_data["player"]

        original_match = Match.objects.get(pk=match_id)

        is_participant = MatchPlayer.objects.filter(
            match=original_match,
            user=player,
        ).exists()

        if not is_participant:
            raise PermissionDenied(
                "Only an original match participant can request a rematch."
            )

        rematch = prepare_rematch(original_match.pk)

        return success_response(
            MatchSnapshotSerializer(rematch).data,
            "Rematch created successfully. Players must confirm readiness before it starts.",
            status_code=status.HTTP_201_CREATED,
        )

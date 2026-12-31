"""OpenAPI helpers for the player, lobby and match responses."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, inline_serializer
from rest_framework import serializers


class PlayerWriteSchema(serializers.Serializer):
    email = serializers.CharField(required=False, allow_blank=True, max_length=254)
    username = serializers.CharField(required=False, allow_blank=True, max_length=32)
    sec = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=100)
    deviceid = serializers.CharField(max_length=255)


def envelope(name, data, *, paginated=False):
    fields = {
        "success": serializers.BooleanField(),
        "message": serializers.CharField(),
        "data": data,
    }
    if paginated:
        fields["pagination"] = inline_serializer(
            name=name + "Pagination",
            fields={
                "count": serializers.IntegerField(),
                "next": serializers.URLField(allow_null=True),
                "previous": serializers.URLField(allow_null=True),
            },
        )
    return inline_serializer(name=name, fields=fields)


PLAYER_QUERY = OpenApiParameter(
    "player_id", OpenApiTypes.INT, OpenApiParameter.QUERY, required=True,
    description="ID of an existing Player.",
)
PAGINATION_QUERY = [
    OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number, starting at 1."),
    OpenApiParameter("page_size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Results per page, up to 100."),
]


def error_responses(*codes):
    descriptions = {
        400: "Invalid request or player reference.",
        403: "Operation is not permitted.",
        404: "Resource not found.",
        409: "Conflict with the current game state.",
        500: "Unexpected server error.",
    }
    return {code: OpenApiResponse(response=OpenApiTypes.OBJECT, description=descriptions[code]) for code in codes}

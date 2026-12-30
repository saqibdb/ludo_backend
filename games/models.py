import uuid
from datetime import timedelta

from django.utils import timezone


# Retained for the historical 0001 migration.
def room_expiry():
    return timezone.now() + timedelta(hours=24)


def room_code():
    return uuid.uuid4().hex[:8].upper()

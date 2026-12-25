from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from coopguard_platform.models import Cooperative


class CooperativeLifecycleService:
    ALLOWED_TRANSITIONS = {
        Cooperative.Status.PENDING: {Cooperative.Status.ACTIVE, Cooperative.Status.CLOSED},
        Cooperative.Status.ACTIVE: {Cooperative.Status.SUSPENDED, Cooperative.Status.CLOSED},
        Cooperative.Status.SUSPENDED: {Cooperative.Status.ACTIVE, Cooperative.Status.CLOSED},
        Cooperative.Status.CLOSED: set(),
    }

    @classmethod
    @transaction.atomic
    def transition(cls, cooperative: Cooperative, new_status: str, *, reason: str) -> Cooperative:
        if not reason.strip():
            raise ValidationError("A lifecycle transition reason is required")
        if new_status not in cls.ALLOWED_TRANSITIONS.get(cooperative.status, set()):
            raise ValidationError(
                f"Cannot transition cooperative from {cooperative.status} to {new_status}"
            )
        cooperative.status = new_status
        cooperative.updated_at = timezone.now()
        cooperative.save(update_fields=("status", "updated_at"))
        return cooperative

from django.db import models
class TenantProbe(models.Model):
    """PostgreSQL isolation proof record; replace by the cooperative registry in Phase 2."""

    id = models.UUIDField(primary_key=True)
    cooperative_id = models.UUIDField()
    name = models.CharField(max_length=100)

    class Meta:
        db_table = "tenancy_tenant_probe"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="tenant_probe_cooperative_id_id_uk",
            )
        ]


class TenantProbeChild(models.Model):
    """Composite-FK proof record; not a business-domain model."""

    id = models.UUIDField(primary_key=True)
    cooperative_id = models.UUIDField()
    parent_id = models.UUIDField()
    name = models.CharField(max_length=100)

    class Meta:
        db_table = "tenancy_tenant_probe_child"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="tenant_probe_child_cooperative_id_id_uk",
            ),
        ]

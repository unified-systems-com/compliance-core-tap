"""Recommendation set — a named bundle of recommendations."""

from typing import Any, ClassVar

from django.db import models

from tap_grid.event_time import NO_EVENT_TIME
from tap_grid.models import BaseModel
from tap_grid.natural_key import KEYLESS, Keyless

from .compliance_recommendation import REQUIRED_TEXT, display_name, require_text

_FIELD_SCHEMAS: dict[str, Any] = {"title": REQUIRED_TEXT, "summary": REQUIRED_TEXT}
_REQUIRED = list(_FIELD_SCHEMAS)


class ComplianceRecommendationSet(BaseModel):
    """A named bundle of recommendations: "all mariadb", or one owner's share of it.

    A set holds membership and nothing else. It has no status, a recommendation may be in any number of
    sets, and sets may overlap: nothing about a recommendation differs between the sets that include it.

    Spec: specs/spec-compliance-core-v0.md (`req-compliance-core-recommendation`)
    """

    ENTITY_TYPE: ClassVar[str] = "compliance_core__compliance_recommendation_set"
    # Keyless on purpose (owner decision, 2026-12-28): a set is written by an author, like its members.
    NATURAL_KEY: ClassVar[Keyless] = KEYLESS
    NATURAL_KEY_REASON: ClassVar[str] = (
        "authored: a set is written by an author to bundle recommendations, and observes no source object"
    )
    EVENT_TIME: ClassVar[Any] = NO_EVENT_TIME
    ENTITY_NAME: ClassVar[str] = "Recommendation Set"
    ENTITY_DESCRIPTION: ClassVar[str] = (
        "A named bundle of recommendations. It holds membership only; sets may overlap."
    )
    ENTITY_ICON: ClassVar[str] = "recommendation-set"
    DEFAULT_DIMENSIONS: ClassVar[dict[str, str]] = {"compliance": "recommendation-set"}

    #: Membership is a reference, not containment: retiring a set retires no recommendation.
    OUTBOUND_EDGES: ClassVar[list[dict[str, Any]]] = [
        {
            "nodes": [{"type": "compliance_core__compliance_recommendation"}],
            "edges": [{"type": "INCLUDES_COMPLIANCE_RECOMMENDATION__compliance_core"}],
        },
    ]

    FIELD_CRUD_SCHEMA: ClassVar[dict[str, Any]] = _FIELD_SCHEMAS
    FIELD_VALIDATION_SCHEMA: ClassVar[dict[str, Any]] = {
        name: {"validation": "jsonschema", "schema": schema} for name, schema in _FIELD_SCHEMAS.items()
    }
    CREATE_REQUIRED: ClassVar[list[str]] = _REQUIRED
    REPLACE_REQUIRED: ClassVar[list[str]] = _REQUIRED

    title = models.TextField(help_text="The bundle's name.")
    summary = models.TextField(help_text="Why these recommendations belong together.")

    class Meta(BaseModel.Meta):
        db_table = "compliance_core__compliance_recommendation_set"

    def validate(self) -> None:
        """Both fields are required text: an empty one is refused on the field."""
        require_text(self, _REQUIRED)

    def get_name(self) -> str:
        return display_name(self.title)

    def __str__(self) -> str:
        return self.get_name()

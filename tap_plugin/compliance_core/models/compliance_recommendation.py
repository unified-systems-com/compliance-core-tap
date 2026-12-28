"""Recommendation — one proposed action that would address one or more findings."""

from typing import Any, ClassVar

from django.core.exceptions import ValidationError
from django.db import models

from tap_grid.event_time import NO_EVENT_TIME
from tap_grid.models import BaseModel, Entity, clamp_to_fields
from tap_grid.natural_key import KEYLESS, Keyless

#: The documented conventions for `category`. The field is open: any other value is stored and shown as
#: written (`req-compliance-core-recommendation-2`). Nothing refuses a value for being outside this list.
CATEGORY_CONVENTION: tuple[str, ...] = ("upgrade", "remove", "replace_base_image", "configure", "mitigate")

#: Text an author must write. The value is stored as sent; `require_text` refuses a blank one, naming the field.
REQUIRED_TEXT: dict[str, Any] = {"type": "string"}

AUTHORED_REASON = (
    "authored: a recommendation is written by an author, and the writing skill checks for an existing one "
    "before writing another"
)

_FIELD_SCHEMAS: dict[str, Any] = {
    "title": REQUIRED_TEXT,
    "summary": REQUIRED_TEXT,
    "evidence": REQUIRED_TEXT,
    "instructions": REQUIRED_TEXT,
    "category": REQUIRED_TEXT,
}
_REQUIRED = list(_FIELD_SCHEMAS)


def require_text(record: Any, fields: list[str]) -> None:
    """Refuse a record whose required text is empty or only white space, naming each such field."""
    blank = {name: [f"{name} is required and must not be empty."] for name in fields if not str(getattr(record, name) or "").strip()}
    if blank:
        raise ValidationError(blank)


def display_name(title: str) -> str:
    """The node's display name: the title, cut to what an entity's name holds. The whole title stays in `title`."""
    return clamp_to_fields(title, (Entity, "name"))


class ComplianceRecommendation(BaseModel):
    """One proposed action, scoped to the thing it changes: "remove the mariadb client libraries from image X".

    It is authored, not observed: an agent working for a user, or a person, writes it. `summary` is for the
    person; `evidence` is what the author saw that led to the action, with the queries and when they ran;
    `instructions` is for the user's agent and states the end state and how to check it, never commands to run.
    The three are stored exactly as written and no page renders them as markup.

    It has no status. Whether it worked is read from the status of the findings it points at
    (`RECOMMENDED_FOR_COMPLIANCE_FINDING`), which their producers set. What it changes is an edge
    (`SCOPED_TO_COMPLIANCE_RECOMMENDATION_TARGET`), and the sets it belongs to are edges onto it
    (`INCLUDES_COMPLIANCE_RECOMMENDATION`). Who wrote it and when are read from grid history.

    Spec: specs/spec-compliance-core-v0.md (`req-compliance-core-recommendation`)
    """

    ENTITY_TYPE: ClassVar[str] = "compliance_core__compliance_recommendation"
    # Keyless on purpose (owner decision, 2026-12-28): two records with the same fields are two recommendations.
    NATURAL_KEY: ClassVar[Keyless] = KEYLESS
    NATURAL_KEY_REASON: ClassVar[str] = AUTHORED_REASON
    # No event time: nothing here says when a thing happened in the world; when it was written is grid history.
    EVENT_TIME: ClassVar[Any] = NO_EVENT_TIME
    ENTITY_NAME: ClassVar[str] = "Recommendation"
    ENTITY_DESCRIPTION: ClassVar[str] = (
        "One proposed action that would address one or more findings, scoped to the thing it changes, with "
        "what was observed and what end state to reach."
    )
    ENTITY_ICON: ClassVar[str] = "recommendation"
    DEFAULT_DIMENSIONS: ClassVar[dict[str, str]] = {"compliance": "recommendation"}

    #: Both are plain references: retiring a recommendation retires neither a finding nor a target.
    OUTBOUND_EDGES: ClassVar[list[dict[str, Any]]] = [
        {
            "nodes": [{"type": "compliance_core__compliance_finding"}],
            "edges": [{"type": "RECOMMENDED_FOR_COMPLIANCE_FINDING__compliance_core"}],
        },
        # No "nodes" key: a target is whatever a producer's world offers (a package, an image, a host,
        # a repository), and compliance_core must not name a producer's types.
        {"edges": [{"type": "SCOPED_TO_COMPLIANCE_RECOMMENDATION_TARGET__compliance_core"}]},
    ]
    INBOUND_EDGES: ClassVar[list[dict[str, Any]]] = [
        {
            "nodes": [{"type": "compliance_core__compliance_recommendation_set"}],
            "edges": [{"type": "INCLUDES_COMPLIANCE_RECOMMENDATION__compliance_core"}],
        },
    ]

    FIELD_CRUD_SCHEMA: ClassVar[dict[str, Any]] = _FIELD_SCHEMAS
    FIELD_VALIDATION_SCHEMA: ClassVar[dict[str, Any]] = {
        name: {"validation": "jsonschema", "schema": schema} for name, schema in _FIELD_SCHEMAS.items()
    }
    CREATE_REQUIRED: ClassVar[list[str]] = _REQUIRED
    REPLACE_REQUIRED: ClassVar[list[str]] = _REQUIRED

    # Authored text has no documented length, so none is assumed (unbounded columns).
    title = models.TextField(help_text="One line naming the action.")
    summary = models.TextField(help_text="For the person: what to do, why, what it would clear, and the trade-offs.")
    evidence = models.TextField(
        help_text="What the author observed that leads to the instructions, with the queries and when they ran."
    )
    instructions = models.TextField(
        help_text="For the user's agent: the end state to reach and how to check it. Never commands to run."
    )
    category = models.TextField(
        help_text="Open text. Conventions: upgrade, remove, replace_base_image, configure, mitigate."
    )

    class Meta(BaseModel.Meta):
        db_table = "compliance_core__compliance_recommendation"

    def validate(self) -> None:
        """Every field is required text: an empty one is refused on the field (`req-compliance-core-recommendation-7`)."""
        require_text(self, _REQUIRED)

    def get_name(self) -> str:
        return display_name(self.title)

    def __str__(self) -> str:
        return self.get_name()

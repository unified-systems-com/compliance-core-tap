"""VEX statement — one producer's claim about whether a vulnerability affects a product."""

from typing import Any, ClassVar

from django.db import models
from tap_plugin.compliance_core.models.compliance_exception import INSTANT_SCHEMA

from tap_grid.event_time import Moment
from tap_grid.models import BaseModel

#: The statement's own lifecycle, which this type defines; not a vocabulary taken from a standard.
STATE_VALUES: tuple[str, ...] = ("current", "withdrawn")

#: The OpenVEX status values: the documented convention, not a closed list (req-compliance-core-vex-statement-3).
STATUS_CONVENTION: tuple[str, ...] = ("not_affected", "affected", "fixed", "under_investigation")
#: The five OpenVEX justification labels, spelled as OpenVEX spells them: the convention, not a closed list.
JUSTIFICATION_CONVENTION: tuple[str, ...] = (
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
)

_FIELD_SCHEMAS: dict[str, Any] = {
    "source": {"type": "string", "maxLength": 64},
    "source_key": {"type": "string", "maxLength": 512},
    "name": {"type": "string", "minLength": 1, "maxLength": 255},
    "state": {"type": "string", "enum": list(STATE_VALUES)},
    "status": {"type": "string", "minLength": 1, "maxLength": 64},
    "justification": {"type": ["string", "null"], "minLength": 1, "maxLength": 128},
    "status_notes": {"type": ["string", "null"]},
    "impact_statement": {"type": ["string", "null"]},
    "action_statement": {"type": ["string", "null"]},
    "author": {"type": ["string", "null"], "maxLength": 512},
    "stated_at": INSTANT_SCHEMA,
    "revised_at": INSTANT_SCHEMA,
    # One entry per binary package: unique, non-empty names, and nothing but names (no architecture).
    "binary_packages": {
        "type": ["array", "null"],
        "items": {"type": "string", "minLength": 1},
        "uniqueItems": True,
    },
}


class ComplianceVexStatement(BaseModel):
    """A VEX statement: a producer's claim that a vulnerability does or does not affect a product.

    It is a claim, not a decision. `compliance_exception` is the approved decision, with an
    approver, a review date and an expiry; a statement has none of those and must never read as
    one. A VDR plugin may raise an exception from a statement after someone approves it, and the
    exception then cites the statement (`CITES_COMPLIANCE_VEX_STATEMENT`).

    Any producer writes it: a scanner that keeps VEX annotations (Anchore), an SBOM matcher that
    reads a CycloneDX `analysis` block, an importer of OpenVEX or CSAF documents. Each producer
    keeps its own statement under its own key, so two producers saying opposite things are two
    nodes, never one overwritten by the other.

    The vulnerability, the product and any finding the producer applied the statement to are edges
    (`ASSESSES_COMPLIANCE_VULNERABILITY`, `SCOPED_TO_COMPLIANCE_VEX_PRODUCT`,
    `ADDRESSES_COMPLIANCE_FINDING`). `status` and `justification` are open: the OpenVEX values are the
    convention, and a producer whose source goes further (Anchore's `fix_not_planned`) keeps its
    word rather than losing it (Q4c, Q51c).

    Spec: specs/spec-compliance-core-v0.md (`req-compliance-core-vex-statement`)
    """

    ENTITY_TYPE: ClassVar[str] = "compliance_core__compliance_vex_statement"
    # WHO said it and WHAT THEY CALL IT. The producer's own stable id for the statement (Anchore's
    # annotation uuid within its scope, an OpenVEX statement's @id), never the status, which is the
    # thing that changes. A source with no statement id (an OS vendor's per-stream status table)
    # keys on the claim: vulnerability, product and status, so a status change withdraws the old
    # statement and writes a new one (req-compliance-core-vex-statement-11).
    NATURAL_KEY: ClassVar[tuple[str, ...]] = ("source", "source_key")
    # Event time: when the producer made the statement. revised_at is the producer editing it.
    EVENT_TIME: ClassVar[Moment] = Moment("stated_at", "created")
    ENTITY_NAME: ClassVar[str] = "VEX Statement"
    ENTITY_DESCRIPTION: ClassVar[str] = (
        "One producer's claim that a vulnerability does, or does not, affect a product, with the "
        "status, justification and statements VEX carries. A claim, not an approved exception."
    )
    ENTITY_ICON: ClassVar[str] = "vex-statement"
    DEFAULT_DIMENSIONS: ClassVar[dict[str, str]] = {"compliance": "vex-statement"}

    OUTBOUND_EDGES: ClassVar[list[dict[str, Any]]] = [
        {
            "nodes": [{"type": "compliance_core__compliance_vulnerability"}],
            "edges": [{"type": "ASSESSES_COMPLIANCE_VULNERABILITY__compliance_core"}],
        },
        # No "nodes" key: a product is whatever the producer's world has (an image, a package, an
        # application version), and compliance_core must not name a producer's types.
        {"edges": [{"type": "SCOPED_TO_COMPLIANCE_VEX_PRODUCT__compliance_core"}]},
        {
            "nodes": [{"type": "compliance_core__compliance_finding"}],
            "edges": [{"type": "ADDRESSES_COMPLIANCE_FINDING__compliance_core"}],
        },
    ]
    INBOUND_EDGES: ClassVar[list[dict[str, Any]]] = [
        {
            "nodes": [{"type": "compliance_core__compliance_exception"}],
            "edges": [{"type": "CITES_COMPLIANCE_VEX_STATEMENT__compliance_core"}],
        },
    ]

    FIELD_CRUD_SCHEMA: ClassVar[dict[str, Any]] = _FIELD_SCHEMAS
    FIELD_VALIDATION_SCHEMA: ClassVar[dict[str, Any]] = {
        name: {"validation": "jsonschema", "schema": schema} for name, schema in _FIELD_SCHEMAS.items()
    }
    # State and status are declared, never defaulted: a statement with no status says nothing, and
    # one with no state could be read as current when it was withdrawn.
    CREATE_REQUIRED: ClassVar[list[str]] = ["name", "state", "status"]

    #: The producer that made the statement (its plugin slug). Half of the natural key.
    source = models.CharField(max_length=64, blank=True, default="")
    #: The producer's own stable id for the statement, verbatim. Opaque here.
    source_key = models.CharField(max_length=512, blank=True, default="")
    name = models.CharField(max_length=255, blank=True, default="")
    state = models.CharField(
        max_length=16,
        db_index=True,
        help_text="current: the producer still makes the statement. withdrawn: the producer no longer does; "
        "the node is kept so the history shows it, and it is not a claim to rely on.",
    )
    status = models.CharField(
        max_length=64,
        db_index=True,
        help_text="The VEX status as the producer gave it. Open; the convention is OpenVEX's not_affected, "
        "affected, fixed and under_investigation.",
    )
    justification = models.CharField(  # noqa: DJ001  (req-compliance-core-vex-statement-2: null = unobserved)
        max_length=128,
        null=True,
        blank=True,
        default=None,
        db_index=True,
        help_text="Why the status holds, as the producer gave it. Open; the convention is OpenVEX's five labels "
        "(component_not_present and the rest). Null when none was given.",
    )
    status_notes = models.TextField(  # noqa: DJ001  (req-compliance-core-vex-statement-2: null = unobserved)
        null=True, blank=True, default=None, help_text="The author's notes on the status, as given."
    )
    impact_statement = models.TextField(  # noqa: DJ001  (req-compliance-core-vex-statement-2: null = unobserved)
        null=True, blank=True, default=None, help_text="Why the product is not affected, in the author's words."
    )
    action_statement = models.TextField(  # noqa: DJ001  (req-compliance-core-vex-statement-2: null = unobserved)
        null=True, blank=True, default=None, help_text="What to do about an affected product, in the author's words."
    )
    author = models.CharField(  # noqa: DJ001  (req-compliance-core-vex-statement-2: null = unobserved)
        max_length=512,
        null=True,
        blank=True,
        default=None,
        help_text="Who made the statement (a vendor, an organization, a person), as the producer names them.",
    )
    stated_at = models.DateTimeField(
        null=True, blank=True, default=None, help_text="When the producer says the statement was made."
    )
    revised_at = models.DateTimeField(
        null=True, blank=True, default=None, help_text="When the producer says the statement was last changed."
    )
    binary_packages = models.JSONField(
        null=True,
        blank=True,
        default=None,
        help_text="When the product is a source package, the names of the binary packages the producer's source "
        "lists with it for this statement, one per package, as written. Null = the source pairs none with it "
        "(unobserved); [] = it states the product alone.",
    )

    class Meta(BaseModel.Meta):
        db_table = "compliance_core__compliance_vex_statement"

    def get_name(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.get_name()

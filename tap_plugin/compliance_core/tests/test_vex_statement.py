"""The VEX statement node and its four edges (`req-compliance-core-vex-statement`).

Everything goes through the service layer or the GRIFT importer, as a producer's write would. The
payloads are the shape Anchore returns for an image's VEX annotation, which is the first producer.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration
from tap_plugin.compliance_core.models.compliance_vex_statement import JUSTIFICATION_CONVENTION, STATUS_CONVENTION
from tap_plugin.compliance_core.tests.conftest import dimension_view

from tap_grid.constraints import InvalidEdgeError
from tap_grid.grift import grift_import
from tap_grid.grift.upgrade import build_header
from tap_grid.models import Entity
from tap_grid.registry import get_model_class
from tap_grid.services import create_edge, create_node

CC = "compliance_core__compliance_"
STATEMENT = f"{CC}vex_statement"
VULN = f"{CC}vulnerability"
FINDING = f"{CC}finding"
EXCEPTION = f"{CC}exception"
BOUNDARY = f"{CC}boundary"
ASSESSES = "ASSESSES_COMPLIANCE_VULNERABILITY__compliance_core"
SCOPED = "SCOPED_TO_COMPLIANCE_VEX_PRODUCT__compliance_core"
ADDRESSES = "ADDRESSES_COMPLIANCE_FINDING__compliance_core"
CITES = "CITES_COMPLIANCE_VEX_STATEMENT__compliance_core"
EDGES = Path(__file__).resolve().parents[1] / "edges"

STATEMENT_PAYLOAD: dict[str, Any] = {
    "source": "anchore",
    "source_key": "scanner-1|image|sha256:abc|2f1c0e6a-0000-4000-8000-000000000001",
    "name": "CVE-2026-1000 not_affected in openssl 3.0.1",
    "state": "current",
    "status": "not_affected",
    "justification": "vulnerable_code_not_in_execute_path",
}
NULLABLE = (
    "justification",
    "status_notes",
    "impact_statement",
    "action_statement",
    "author",
    "stated_at",
    "revised_at",
    "binary_packages",
)


def _node(type_slug: str, payload: dict[str, Any]) -> Entity:
    result = create_node(type_slug, payload)
    assert result.success, result.errors  # nosec B101
    return Entity.objects.get(pk=result.entity_id)


def _row(entity: Entity) -> Any:
    return get_model_class(STATEMENT).objects.get(entity=entity)


def _ok(payload: dict[str, Any]) -> bool:
    return create_node(STATEMENT, payload).success


def _doc(fields: dict[str, Any]) -> dict[str, Any]:
    document: dict[str, Any] = {
        "_reserved": {},
        "batches": [
            {
                "batch_entity": {"entity_id": str(uuid.uuid4()), "entity_type": "batch", "name": "vex", "dimensions": {}},
                "batch_node": {"name": "vex", "description": "", "description_json": None, "source": "test", "metadata": {}},
                "nodes": [{"entity": {"ref": "s", "entity_type": STATEMENT, "name": fields["name"], "dimensions": {}}, "node": dict(fields)}],
                "edges": [],
            }
        ],
    }
    document["metadata"] = build_header(document)
    return document


@pytest.mark.django_db
class TestNode:
    def test_type_key_and_dimension(self) -> None:
        """req-compliance-core-vex-statement-1."""
        model = get_model_class(STATEMENT)
        assert model.ENTITY_TYPE == STATEMENT
        assert model.NATURAL_KEY == ("source", "source_key")
        entity = _node(STATEMENT, STATEMENT_PAYLOAD)
        assert dimension_view(entity) == {"compliance": "vex-statement"}
        assert entity.name == STATEMENT_PAYLOAD["name"]

    @pytest.mark.parametrize("missing", ["name", "state", "status"])
    def test_name_state_and_status_are_required(self, missing: str) -> None:
        """req-compliance-core-vex-statement-2: declared, never defaulted."""
        assert not _ok({k: v for k, v in STATEMENT_PAYLOAD.items() if k != missing})

    def test_an_unwritten_field_is_unobserved(self) -> None:
        """req-compliance-core-vex-statement-2."""
        payload = {k: v for k, v in STATEMENT_PAYLOAD.items() if k != "justification"}
        row = _row(_node(STATEMENT, payload))
        assert {f: getattr(row, f) for f in NULLABLE} == dict.fromkeys(NULLABLE)

    @pytest.mark.parametrize("status", [*STATUS_CONVENTION, "resolved_with_pedigree", "exploitable"])
    def test_status_is_open(self, status: str) -> None:
        """req-compliance-core-vex-statement-3: the OpenVEX values and a producer's own words alike."""
        assert _row(_node(STATEMENT, {**STATEMENT_PAYLOAD, "status": status})).status == status

    @pytest.mark.parametrize("justification", [*JUSTIFICATION_CONVENTION, "fix_not_planned"])
    def test_justification_is_open_and_keeps_anchores_sixth(self, justification: str) -> None:
        """req-compliance-core-vex-statement-3: Anchore's fix_not_planned is kept as written."""
        row = _row(_node(STATEMENT, {**STATEMENT_PAYLOAD, "justification": justification}))
        assert row.justification == justification

    @pytest.mark.parametrize(("field", "bad"), [("status", ""), ("status", 3), ("justification", ""), ("justification", 1)])
    def test_an_empty_or_non_string_word_is_refused(self, field: str, bad: Any) -> None:
        """req-compliance-core-vex-statement-3: open is not unchecked."""
        assert not _ok({**STATEMENT_PAYLOAD, field: bad})

    @pytest.mark.parametrize("state", ["current", "withdrawn"])
    def test_state_takes_the_two_lifecycle_values(self, state: str) -> None:
        """req-compliance-core-vex-statement-4."""
        assert _row(_node(STATEMENT, {**STATEMENT_PAYLOAD, "state": state})).state == state

    @pytest.mark.parametrize("bad", ["", "retracted", "Current", None])
    def test_state_outside_the_two_is_refused(self, bad: Any) -> None:
        """req-compliance-core-vex-statement-4."""
        assert not _ok({**STATEMENT_PAYLOAD, "state": bad})

    @pytest.mark.parametrize("field", ["stated_at", "revised_at"])
    def test_times_are_instants(self, field: str) -> None:
        assert _ok({**STATEMENT_PAYLOAD, field: "2026-11-01T10:00:00Z"})
        assert not _ok({**STATEMENT_PAYLOAD, "source_key": "k2", field: "2026-11-01"})

    def test_withdrawal_is_one_node_under_its_key(self) -> None:
        """req-compliance-core-vex-statement-5: a re-sent statement under its key, now withdrawn, is the same node."""
        for state in ("current", "withdrawn"):
            result = grift_import(_doc({**STATEMENT_PAYLOAD, "state": state}))
            assert result.success, result.errors
        rows = get_model_class(STATEMENT).objects.live()
        assert rows.count() == 1
        assert rows.get().state == "withdrawn"

    def test_two_producers_saying_opposite_things_are_two_nodes(self) -> None:
        """req-compliance-core-vex-statement-5: each producer keeps its own claim."""
        for source, status in (("anchore", "not_affected"), ("computing_core", "affected")):
            assert grift_import(_doc({**STATEMENT_PAYLOAD, "source": source, "status": status})).success
        assert {(r.source, r.status) for r in get_model_class(STATEMENT).objects.live()} == {
            ("anchore", "not_affected"),
            ("computing_core", "affected"),
        }


@pytest.mark.django_db
class TestEdges:
    def _nodes(self) -> dict[str, Entity]:
        return {
            "statement": _node(STATEMENT, STATEMENT_PAYLOAD),
            "vulnerability": _node(VULN, {"vuln_id": "CVE-2026-1000"}),
            "finding": _node(FINDING, {"name": "f", "source": "anchore", "source_key": "f1"}),
            "exception": _node(EXCEPTION, {"name": "e"}),
            "other": _node(BOUNDARY, {"name": "an image stand-in", "source": "test", "source_key": "b1"}),
        }

    def test_the_sentences_connect_and_carry_their_dimension(self) -> None:
        """req-compliance-core-vex-statement-6."""
        n = self._nodes()
        made = [
            (create_edge(n["statement"], n["vulnerability"], ASSESSES), "vex-statement"),
            (create_edge(n["statement"], n["other"], SCOPED, properties={"role": "product", "locator": "sha256:abc"}), "vex-statement"),
            (create_edge(n["statement"], n["finding"], ADDRESSES), "vex-statement"),
            (create_edge(n["exception"], n["statement"], CITES), "exception"),
        ]
        for edge, dimension in made:
            assert dimension_view(edge.entity).get("compliance") == dimension

    def test_a_product_may_be_any_node_and_its_role_is_open(self) -> None:
        """req-compliance-core-vex-statement-6: the wildcard target, and role kept as written."""
        n = self._nodes()
        for target, role in (("other", "product"), ("finding", "subcomponent"), ("vulnerability", "component")):
            edge = create_edge(n["statement"], n[target], SCOPED, properties={"role": role})
            assert edge.properties == {"role": role}

    @pytest.mark.parametrize("bad", [{"role": ""}, {"role": 1}, {"locator": ""}, {"role": "product", "why": "x"}])
    def test_product_properties_are_checked(self, bad: dict[str, Any]) -> None:
        n = self._nodes()
        with pytest.raises(Exception):  # noqa: B017, PT011 - the grid's property-schema refusal type varies by core version
            create_edge(n["statement"], n["other"], SCOPED, properties=bad)

    @pytest.mark.parametrize(
        ("src", "edge", "dst"),
        [
            # statement -> exception by ASSESSES is not here: an exception declares no inbound edges,
            # so the grid's permission union lets it in (as req-compliance-core-exception-instance-5 notes).
            ("vulnerability", ASSESSES, "statement"),
            ("statement", CITES, "exception"),
            ("statement", ADDRESSES, "vulnerability"),
            ("vulnerability", CITES, "statement"),
        ],
    )
    def test_the_wrong_way_round_or_wrong_type_is_refused(self, src: str, edge: str, dst: str) -> None:
        """req-compliance-core-vex-statement-6: refused wherever one end is a type this plugin closes."""
        n = self._nodes()
        with pytest.raises(InvalidEdgeError):
            create_edge(n[src], n[dst], edge)

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="Issue# 397 - tap: an edge definition's sources admit the edge while its targets are not checked against "
        "the source node's own OUTBOUND_EDGES, so an end that declares no inbound edges lets a wrong target in",
    )
    @pytest.mark.parametrize("edge", [ASSESSES, ADDRESSES])
    def test_a_statement_edge_to_an_open_wrong_target_is_refused(self, edge: str) -> None:
        """req-compliance-core-vex-statement-10: pinned so the day core enforces targets, this passes and must be unmarked."""
        n = self._nodes()
        with pytest.raises(InvalidEdgeError):
            create_edge(n["statement"], n["exception"], edge)

    def test_every_edge_is_a_plain_reference(self) -> None:
        """req-compliance-core-vex-statement-6: plain identity, and nothing the statement points at retires with it."""
        for slug in (ASSESSES, SCOPED, ADDRESSES, CITES):
            body = json.loads((EDGES / f"{slug.removesuffix('__compliance_core')}.edge.json").read_text())
            assert body["identity"] == {"discriminators": []}
        assert get_model_class(STATEMENT).CONTAINMENT_EDGES == ()
        assert CITES not in get_model_class(EXCEPTION).CONTAINMENT_EDGES

    def test_a_statement_is_not_an_exception(self) -> None:
        """req-compliance-core-vex-statement-7: no approver, review date or expiry on a claim."""
        fields = {f.name for f in get_model_class(STATEMENT)._meta.concrete_fields}
        assert not fields & {"approver", "review_by", "expires_at", "granted_at", "kind"}


@pytest.mark.django_db
@pytest.mark.spec("req-compliance-core-vex-statement-12")
class TestBinaryPackages:
    """The binary package names a producer's source lists with a source-package product, kept as written."""

    @pytest.mark.parametrize("names", [["widget", "widget-tools", "widget-headers"], ["kernel-tools"], [], None])
    def test_a_list_of_names_or_null_is_kept_as_written(self, names: Any) -> None:
        row = _row(_node(STATEMENT, {**STATEMENT_PAYLOAD, "binary_packages": names}))
        assert row.binary_packages == names

    @pytest.mark.parametrize(
        "bad",
        ["widget-tools", {"widget-tools": "x86_64"}, [""], [3], [None], [["widget-tools"]], ["widget", "widget"]],
    )
    def test_anything_but_unique_non_empty_names_is_refused(self, bad: Any) -> None:
        assert not _ok({**STATEMENT_PAYLOAD, "binary_packages": bad})

    def test_unwritten_is_null(self) -> None:
        assert _row(_node(STATEMENT, STATEMENT_PAYLOAD)).binary_packages is None

    def test_a_resent_list_replaces_the_held_one_and_null_clears_it(self) -> None:
        """Through GRIFT, as a producer re-sends a statement: never merged with what the grid held."""
        for names in (["widget", "widget-tools", "widget-headers"], ["widget-tools"], None):
            result = grift_import(_doc({**STATEMENT_PAYLOAD, "binary_packages": names}))
            assert result.success, result.errors
            rows = get_model_class(STATEMENT).objects.live()
            assert rows.count() == 1
            assert rows.get().binary_packages == names

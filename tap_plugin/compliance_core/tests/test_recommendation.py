"""The recommendation node, the recommendation set and their three edges (`req-compliance-core-recommendation`).

Everything goes through the service layer or the GRIFT importer, as an author's write would. `SplitFix` is the
shape the spec describes: one fix spread over two images is two recommendations, bundled in a set for the whole
fix and, overlapping it, a set for one owner's share.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration
from tap_plugin.compliance_core.models.compliance_recommendation import CATEGORY_CONVENTION
from tap_plugin.compliance_core.tests.conftest import dimension_view

from tap_grid.constraints import InvalidEdgeError
from tap_grid.event_time import NO_EVENT_TIME
from tap_grid.grift import grift_import
from tap_grid.grift.upgrade import build_header
from tap_grid.models import Entity
from tap_grid.natural_key import KEYLESS
from tap_grid.registry import get_model_class
from tap_grid.services import create_edge, create_node, delete_node

CC = "compliance_core__compliance_"
RECOMMENDATION = f"{CC}recommendation"
SET = f"{CC}recommendation_set"
FINDING = f"{CC}finding"
ARTIFACT = f"{CC}artifact"
RECOMMENDS = "RECOMMENDED_FOR_COMPLIANCE_FINDING__compliance_core"
TARGET = "SCOPED_TO_COMPLIANCE_RECOMMENDATION_TARGET__compliance_core"
INCLUDES = "INCLUDES_COMPLIANCE_RECOMMENDATION__compliance_core"
EDGES = Path(__file__).resolve().parents[1] / "edges"

RECOMMENDATION_OK: dict[str, Any] = {
    "title": "Remove the examplelib client libraries from image one",
    "summary": "Nothing in image one loads examplelib. Removing it clears the findings on it.",
    "evidence": "examplelib-client 10.11 is installed in image one (query q1, 2099-01-01).\n2 findings sit on it.",
    "instructions": "End state: image one has no examplelib-client package.\nCheck: the package list does not name it.",
    "category": "remove",
}
SET_OK: dict[str, Any] = {"title": "All examplelib", "summary": "Every image that carries examplelib."}
REQUIRED = ("title", "summary", "evidence", "instructions", "category")


def _node(type_slug: str, payload: dict[str, Any]) -> Entity:
    result = create_node(type_slug, payload)
    assert result.success, result.errors  # nosec B101
    return Entity.objects.get(pk=result.entity_id)


def _row(entity: Entity) -> Any:
    return get_model_class(entity.entity_type).objects.get(entity=entity)


def _doc(type_slug: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    document: dict[str, Any] = {
        "_reserved": {},
        "batches": [
            {
                "batch_entity": {"entity_id": str(uuid.uuid4()), "entity_type": "batch", "name": "recommendations", "dimensions": {}},
                "batch_node": {"name": "recommendations", "description": "", "description_json": None, "source": "test", "metadata": {}},
                "nodes": [
                    {
                        "entity": {"entity_id": str(uuid.uuid4()), "entity_type": type_slug, "name": fields.get("title", "x"), "dimensions": {}},
                        "node": dict(fields),
                    }
                    for fields in records
                ],
                "edges": [],
            }
        ],
    }
    document["metadata"] = build_header(document)
    return document


class SplitFix:
    """One fix over two images: a recommendation each, a set for the whole fix and an overlapping set for one owner."""

    def __init__(self) -> None:
        self.images = [
            _node(ARTIFACT, {"name": f"image {n}", "kind": "iiw", "source": "test", "source_key": f"image-{n}"}) for n in ("one", "two")
        ]
        self.findings = [
            _node(FINDING, {"source": "test", "source_key": f"f{n}", "name": f"finding {n}", "status": status})
            for n, status in ((1, "open"), (2, "resolved"), (3, "resolved"))
        ]
        self.first = _node(RECOMMENDATION, RECOMMENDATION_OK)
        self.second = _node(
            RECOMMENDATION, {**RECOMMENDATION_OK, "title": "Remove the examplelib client libraries from image two"}
        )
        self.whole = _node(SET, SET_OK)
        self.owner = _node(SET, {"title": "Team one's share", "summary": "The images team one owns."})
        create_edge(self.first, self.images[0], TARGET)
        create_edge(self.second, self.images[1], TARGET)
        create_edge(self.first, self.findings[0], RECOMMENDS)
        create_edge(self.first, self.findings[1], RECOMMENDS)
        create_edge(self.second, self.findings[2], RECOMMENDS)
        create_edge(self.whole, self.first, INCLUDES)
        create_edge(self.whole, self.second, INCLUDES)
        create_edge(self.owner, self.first, INCLUDES)


@pytest.mark.django_db
class TestTypes:
    @pytest.mark.spec("req-compliance-core-recommendation-1")
    def test_both_types_are_registered_with_their_fields_and_dimension(self) -> None:
        recommendation = _node(RECOMMENDATION, RECOMMENDATION_OK)
        bundle = _node(SET, SET_OK)
        assert dimension_view(recommendation) == {"compliance": "recommendation"}
        assert dimension_view(bundle) == {"compliance": "recommendation-set"}
        row = _row(recommendation)
        assert {f: getattr(row, f) for f in REQUIRED} == RECOMMENDATION_OK
        assert (recommendation.name, bundle.name) == (RECOMMENDATION_OK["title"], SET_OK["title"])
        assert (_row(bundle).title, _row(bundle).summary) == (SET_OK["title"], SET_OK["summary"])
        assert get_model_class(RECOMMENDATION).EVENT_TIME is NO_EVENT_TIME

    @pytest.mark.spec("req-compliance-core-recommendation-1")
    @pytest.mark.parametrize("missing", REQUIRED)
    def test_a_recommendation_missing_a_required_field_is_refused_naming_it(self, missing: str) -> None:
        result = create_node(RECOMMENDATION, {k: v for k, v in RECOMMENDATION_OK.items() if k != missing})
        assert not result.success and missing in str(result.errors)

    @pytest.mark.spec("req-compliance-core-recommendation-1")
    @pytest.mark.parametrize("missing", ["title", "summary"])
    def test_a_set_missing_a_required_field_is_refused_naming_it(self, missing: str) -> None:
        result = create_node(SET, {k: v for k, v in SET_OK.items() if k != missing})
        assert not result.success and missing in str(result.errors)

    @pytest.mark.spec("req-compliance-core-recommendation-1")
    def test_a_long_title_is_kept_whole_and_the_display_name_is_cut(self) -> None:
        title = "t" * 900
        entity = _node(RECOMMENDATION, {**RECOMMENDATION_OK, "title": title})
        assert _row(entity).title == title
        assert title.startswith(entity.name) and len(entity.name) == Entity._meta.get_field("name").max_length

    @pytest.mark.spec("req-compliance-core-recommendation-7")
    @pytest.mark.parametrize("empty", ["", "   ", "\n\t"])
    def test_an_empty_evidence_is_refused_on_the_field(self, empty: str) -> None:
        result = create_node(RECOMMENDATION, {**RECOMMENDATION_OK, "evidence": empty})
        assert not result.success and "evidence" in str(result.errors)

    @pytest.mark.spec("req-compliance-core-recommendation-7")
    def test_the_stored_evidence_is_returned_unchanged(self) -> None:
        evidence = "  <b>not markup</b> & `code`\n\n\t# heading?\ntrailing space \n"
        row = _row(_node(RECOMMENDATION, {**RECOMMENDATION_OK, "evidence": evidence, "instructions": evidence}))
        assert (row.evidence, row.instructions) == (evidence, evidence)

    @pytest.mark.spec("req-compliance-core-recommendation-2")
    @pytest.mark.parametrize("category", [*CATEGORY_CONVENTION, "Rotate Credentials", "re-architect"])
    def test_any_category_is_stored_as_written(self, category: str) -> None:
        assert _row(_node(RECOMMENDATION, {**RECOMMENDATION_OK, "category": category})).category == category

    @pytest.mark.spec("req-compliance-core-recommendation-3")
    @pytest.mark.parametrize("type_slug", [RECOMMENDATION, SET])
    def test_neither_type_has_a_status_and_a_record_that_sends_one_is_refused(self, type_slug: str) -> None:
        assert "status" not in {f.name for f in get_model_class(type_slug)._meta.get_fields()}
        payload = RECOMMENDATION_OK if type_slug == RECOMMENDATION else SET_OK
        result = create_node(type_slug, {**payload, "status": "accepted"})
        assert not result.success and "status" in str(result.errors)
        imported = grift_import(_doc(type_slug, [{**payload, "status": "accepted"}]))
        assert not imported.success and "status" in str(imported.errors)

    @pytest.mark.spec("req-compliance-core-recommendation-6")
    def test_both_types_declare_keyless_with_a_reason(self) -> None:
        for type_slug in (RECOMMENDATION, SET):
            model = get_model_class(type_slug)
            assert model.NATURAL_KEY is KEYLESS and model.NATURAL_KEY_REASON.startswith("authored: ")

    @pytest.mark.spec("req-compliance-core-recommendation-6")
    def test_two_identical_grift_records_make_two_recommendations(self) -> None:
        result = grift_import(_doc(RECOMMENDATION, [RECOMMENDATION_OK, RECOMMENDATION_OK]))
        assert result.success, result.errors
        again = grift_import(_doc(RECOMMENDATION, [RECOMMENDATION_OK]))
        assert again.success, again.errors
        assert get_model_class(RECOMMENDATION).objects.filter(title=RECOMMENDATION_OK["title"]).count() == 3


@pytest.mark.django_db
class TestEdges:
    @pytest.mark.spec("req-compliance-core-recommendation-4")
    def test_the_three_edges_are_plain_references_with_the_ruled_endpoints(self) -> None:
        expected = {
            "RECOMMENDED_FOR_COMPLIANCE_FINDING": ([RECOMMENDATION], [FINDING]),
            "SCOPED_TO_COMPLIANCE_RECOMMENDATION_TARGET": ([RECOMMENDATION], None),
            "INCLUDES_COMPLIANCE_RECOMMENDATION": ([SET], [RECOMMENDATION]),
        }
        for slug, (sources, targets) in expected.items():
            body = json.loads((EDGES / f"{slug}.edge.json").read_text())
            assert (body["slug"], body["sources"], body.get("targets")) == (f"{slug}__compliance_core", sources, targets)
            assert body["identity"] == {"discriminators": []} and "property_schema" not in body
        for model in (get_model_class(RECOMMENDATION), get_model_class(SET)):
            assert not getattr(model, "CONTAINMENT_EDGES", ())

    @pytest.mark.spec("req-compliance-core-recommendation-4")
    def test_the_target_edge_accepts_a_node_of_any_type(self) -> None:
        recommendation = _node(RECOMMENDATION, RECOMMENDATION_OK)
        targets = [
            _node(ARTIFACT, {"name": "an image stand-in", "kind": "iiw", "source": "test", "source_key": "i1"}),
            _node(f"{CC}boundary", {"name": "a host stand-in", "source": "test", "source_key": "h1"}),
            _node(f"{CC}vulnerability", {"vuln_id": "CVE-2099-0001"}),
        ]
        for target in targets:
            assert create_edge(recommendation, target, TARGET).edge_type == TARGET

    @pytest.mark.spec("req-compliance-core-recommendation-4")
    def test_a_wrong_source_is_refused(self) -> None:
        """A type that declares its outbound edges cannot be the source of another's. Core allows an edge when either
        the node type or the edge type permits it, so an endpoint type that declares no edges of its own is not
        refused; the endpoint lists are checked as declared, above."""
        fix = SplitFix()
        wrong = {
            "a set recommending for a finding": (fix.whole, fix.findings[0], RECOMMENDS),
            "a recommendation including a recommendation": (fix.first, fix.second, INCLUDES),
            "a set scoped to a target": (fix.whole, fix.images[0], TARGET),
        }
        accepted = []
        for label, (source, target, edge_type) in wrong.items():
            try:
                create_edge(source, target, edge_type)
            except InvalidEdgeError:
                continue
            accepted.append(label)
        assert accepted == []

    @pytest.mark.spec("req-compliance-core-recommendation-5")
    def test_a_recommendation_in_two_sets_is_one_node_and_retiring_a_set_keeps_it(self) -> None:
        fix = SplitFix()
        from tap_grid.models import Edge

        including = set(Edge.objects.filter(edge_type=INCLUDES, to_entity=fix.first).values_list("from_entity_id", flat=True))
        assert including == {fix.whole.pk, fix.owner.pk}
        assert all(e.properties == {} for e in Edge.objects.filter(edge_type=INCLUDES))
        assert delete_node(fix.owner.pk).success
        fix.first.refresh_from_db()
        assert fix.first.deleted_at is None and _row(fix.first).title == RECOMMENDATION_OK["title"]

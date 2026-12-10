"""FOUND_ON_COMPLIANCE_TARGET: a finding to where it was found (`req-compliance-core-found-on`).

Ruled by George 2026-12-10 on the stackarmor_vdr critical path (Q7a): compliance_core declares a
found-on edge from finding to where it was found, open on the target side, and each scanner writes
it (unified-systems-com/fedramp-20x-vdr-tap#68, SAV-1). The target here is a boundary, a vulnerability
and a scan run, standing in for a producer's host or image so this suite needs no other plugin's types.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration

from tap_grid.constraints import InvalidEdgeError
from tap_grid.models import Entity
from tap_grid.registry import get_model_class
from tap_grid.services import create_edge, create_node, delete_node
from tap_plugin.compliance_core.tests.conftest import dimension_view

PLUGIN = Path(__file__).resolve().parents[1]
SLUG = "FOUND_ON_COMPLIANCE_TARGET__compliance_core"
FINDING_TYPE = "compliance_core__compliance_finding"

PAYLOADS: dict[str, tuple[str, dict[str, Any]]] = {
    "finding": (FINDING_TYPE, {"source": "test", "source_key": "host-a.example#F-1", "name": "CVE-2099-0001"}),
    "boundary": ("compliance_core__compliance_boundary", {"source": "test", "source_key": "host-a", "name": "host-a.example"}),
    "vulnerability": ("compliance_core__compliance_vulnerability", {"vuln_id": "CVE-2099-0001"}),
    "scanner": (
        "compliance_core__compliance_scanner",
        {"source": "test", "scanner_key": "scanner-1", "name": "Scanner", "locator": "host-a.example"},
    ),
    "run": ("compliance_core__compliance_scan_run", {"source": "test", "run_key": "run-1"}),
}


def _nodes() -> dict[str, Any]:
    out = {}
    for name, (type_slug, payload) in PAYLOADS.items():
        result = create_node(type_slug, payload)
        assert result.success, f"{name}: {result.errors}"
        out[name] = get_model_class(type_slug).objects.get(entity=Entity.objects.get(pk=result.entity_id))
    return out


class TestDeclaration:
    @pytest.mark.spec("req-compliance-core-found-on-1")
    def test_the_definition_is_a_finding_to_any_node_with_no_properties(self) -> None:
        definition = json.loads((PLUGIN / "edges" / "FOUND_ON_COMPLIANCE_TARGET.edge.json").read_text())
        assert definition["slug"] == SLUG
        assert definition["name"] == "Found On Compliance Target"
        assert definition["sources"] == [FINDING_TYPE]
        assert "targets" not in definition, "the target is a wildcard: compliance_core names no producer type"
        # A closed, empty schema, not an absent one: core keeps (and only warns about) the properties of a
        # schemaless edge until it enforces req-grid-edge-schema-required-1, so "no properties" is declared.
        assert definition["property_schema"] == {"type": "object", "additionalProperties": False, "properties": {}}
        assert definition["identity"] == {"discriminators": []}
        assert definition["default_dimensions"] == {"compliance": "finding"}

    @pytest.mark.spec("req-compliance-core-found-on-1")
    def test_the_manifest_registers_it(self) -> None:
        manifest = tomllib.loads((PLUGIN / "tap-plugin.toml").read_text())
        assert manifest["edges"][SLUG] == "edges/FOUND_ON_COMPLIANCE_TARGET.edge.json"


@pytest.mark.django_db
class TestEdge:
    @pytest.mark.spec("req-compliance-core-found-on-2")
    def test_a_finding_may_be_found_on_any_node(self) -> None:
        """Including a type that closes its inbound edges (a scan run): the edge's wildcard target admits it."""
        n = _nodes()
        for target in ("boundary", "vulnerability", "run"):
            edge = create_edge(n["finding"].entity, n[target].entity, SLUG)
            assert dimension_view(edge.entity).get("compliance") == "finding", target
            assert not edge.properties, target

    @pytest.mark.spec("req-compliance-core-found-on-3")
    @pytest.mark.parametrize("src", ["scanner", "run", "vulnerability"])
    def test_only_a_finding_is_found_on_something(self, src: str) -> None:
        n = _nodes()
        with pytest.raises(InvalidEdgeError):
            create_edge(n[src].entity, n["boundary"].entity, SLUG)

    @pytest.mark.spec("req-compliance-core-found-on-4")
    def test_a_property_is_refused(self) -> None:
        n = _nodes()
        with pytest.raises(Exception, match=r"(?i)propert|schema"):
            create_edge(n["finding"].entity, n["boundary"].entity, SLUG, properties={"locator": "host-a.example"})

    @pytest.mark.spec("req-compliance-core-found-on-5")
    def test_it_is_a_reference_not_containment(self) -> None:
        """Retiring either end leaves the other live."""
        n = _nodes()
        create_edge(n["finding"].entity, n["boundary"].entity, SLUG)
        assert delete_node(n["boundary"].entity_id, cascade="contained").success
        n["finding"].entity.refresh_from_db()
        assert n["finding"].entity.deleted_at is None
        create_edge(n["finding"].entity, n["vulnerability"].entity, SLUG)
        assert delete_node(n["finding"].entity_id, cascade="contained").success
        n["vulnerability"].entity.refresh_from_db()
        assert n["vulnerability"].entity.deleted_at is None

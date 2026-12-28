"""The recommendation list and one recommendation in full: their two Search runners and the bundle that mounts them
(`req-compliance-core-recommendation-pages`).

The graph is `SplitFix`: one fix over two images, a set for the whole fix and an overlapping set for one owner.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration
from tap_plugin.compliance_core.searches.recommendation_register import (
    NO_SET_SUMMARY,
    PROFILE_VIEWS,
    REGISTER_VIEWS,
    recommendation_profile,
    recommendation_register,
    verbatim_html,
)

from tap_grid.grift import grift_import
from tap_grid.models import Search
from tap_grid.search import execute_search
from tap_grid.services import create_edge, delete_node

from .test_recommendation import ARTIFACT, FINDING, RECOMMENDATION, RECOMMENDATION_OK, RECOMMENDS, SplitFix, _node

KEY = "tap_plugin.compliance_core.searches.recommendation_register"
PACKAGE = Path(__file__).resolve().parent.parent
BUNDLE = PACKAGE / "grift" / "recommendation-pages.grift.json"
LOOKS_LIKE_MARKUP = "<script>alert(1)</script> & <b>bold</b>\n# heading\n**strong** [link](https://example.com)\n  indented\ttab \n"

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "search_readonly"])


def register(view: str = "rows", **inputs: Any) -> dict[str, Any]:
    return recommendation_register(Search(), {"view": view, **inputs}, db_alias="default")


def profile(recommendation: Any, view: str = "header", **inputs: Any) -> dict[str, Any]:
    given = {"recommendation_id": str(recommendation.pk), "view": view, **inputs}
    return recommendation_profile(Search(), given, db_alias="default")


def _bundle() -> dict[str, Any]:
    return json.loads(BUNDLE.read_text(encoding="utf-8"))


def _nodes(entity_type: str) -> list[dict[str, Any]]:
    return [n for batch in _bundle()["batches"] for n in batch["nodes"] if n["entity"]["entity_type"] == entity_type]


class TestRegister:
    @pytest.mark.spec("req-compliance-core-recommendation-pages-1")
    def test_both_runners_are_registered_from_the_manifest(self) -> None:
        from tap_grid.registry import get_search_runner

        assert get_search_runner(f"{KEY}:recommendation-register") is recommendation_register
        assert get_search_runner(f"{KEY}:recommendation-profile") is recommendation_profile

    @pytest.mark.spec("req-compliance-core-recommendation-pages-1")
    @pytest.mark.parametrize(
        ("runner", "inputs", "named"),
        [
            (recommendation_register, {"view": "cards"}, "view"),
            (recommendation_register, {"as_of": "2099-01-01T00:00:00Z"}, "as_of"),
            (recommendation_register, {"max_results": 0}, "max_results"),
            (recommendation_register, {"max_results": True}, "max_results"),
            (recommendation_register, {"set_id": 7}, "set_id"),
            (recommendation_profile, {"view": "rows"}, "view"),
            (recommendation_profile, {"set_id": "x"}, "set_id"),
            (recommendation_profile, {"max_results": "10"}, "max_results"),
            (recommendation_profile, {"recommendation_id": 7}, "recommendation_id"),
        ],
    )
    def test_a_bad_view_input_or_value_is_refused_by_name(self, runner: Any, inputs: dict[str, Any], named: str) -> None:
        with pytest.raises(ValueError, match=named):
            runner(Search(), inputs, db_alias="default")

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_one_row_per_live_recommendation_with_every_field(self) -> None:
        fix = SplitFix()
        rows = register()["rows"]
        assert [r["entity_id"] for r in rows] == [str(fix.first.pk), str(fix.second.pk)]
        fix.first.refresh_from_db()
        assert rows[0] == {
            "entity_id": str(fix.first.pk),
            "title": RECOMMENDATION_OK["title"],
            "category": "remove",
            "targets": "image one",
            "target_count": 1,
            "findings": 2,
            "findings_open": 1,
            "progress": "1 of 2 open",
            "progress_key": "open",
            "sets": "All examplelib, Team one's share",
            "set_count": 2,
            "created_at": fix.first.created_at.isoformat().replace("+00:00", "Z"),
        }
        assert (rows[1]["progress"], rows[1]["progress_key"], rows[1]["sets"]) == ("all 1 resolved", "done", "All examplelib")

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_nothing_linked_is_said_and_never_blank_or_zero_of_zero(self) -> None:
        _node(RECOMMENDATION, RECOMMENDATION_OK)
        (row,) = register()["rows"]
        assert (row["targets"], row["sets"], row["progress"], row["progress_key"]) == (None, None, "no findings linked", "none")
        assert (row["target_count"], row["set_count"], row["findings"], row["findings_open"]) == (0, 0, 0, 0)

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_a_set_id_limits_the_list_to_that_sets_members(self) -> None:
        fix = SplitFix()
        assert [r["entity_id"] for r in register(set_id=str(fix.owner.pk))["rows"]] == [str(fix.first.pk)]
        assert len(register(set_id=str(fix.whole.pk))["rows"]) == 2
        assert len(register(set_id="")["rows"]) == 2
        (scope,) = register("scope", set_id=str(fix.owner.pk))["rows"]
        assert scope == {"key": "set", "label": "Team one's share", "summary": "The images team one owns.", "value": 1}
        assert register("scope")["rows"] == [{"key": "all", "label": "All recommendations", "summary": None, "value": 2}]

    @pytest.mark.spec("req-compliance-core-recommendation-pages-5")
    def test_a_set_id_that_names_no_live_set_returns_no_rows(self) -> None:
        fix = SplitFix()
        retired = str(fix.owner.pk)
        assert delete_node(fix.owner.pk).success
        for bad in ("not-an-id", "00000000-0000-7000-8000-000000000000", str(fix.first.pk), retired):
            assert register(set_id=bad)["rows"] == []
            assert register("scope", set_id=bad)["rows"] == [{"key": "no-set", "label": "No such set", "summary": NO_SET_SUMMARY, "value": 0}]

    @pytest.mark.spec("req-compliance-core-recommendation-pages-5")
    def test_overlapping_sets_list_the_same_recommendation_unchanged(self) -> None:
        """req-compliance-core-recommendation-5 on the page: one recommendation, the same row from either set."""
        fix = SplitFix()
        (from_owner,) = register(set_id=str(fix.owner.pk))["rows"]
        from_whole = next(r for r in register(set_id=str(fix.whole.pk))["rows"] if r["entity_id"] == str(fix.first.pk))
        assert from_owner == from_whole

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_a_retired_recommendation_has_no_row_and_leaves_its_set(self) -> None:
        fix = SplitFix()
        assert delete_node(fix.first.pk).success
        assert [r["entity_id"] for r in register()["rows"]] == [str(fix.second.pk)]
        assert register("scope", set_id=str(fix.owner.pk))["rows"][0]["value"] == 0

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_every_row_is_returned_unless_a_limit_is_given_and_a_cut_list_says_so(self) -> None:
        for n in range(5):
            _node(RECOMMENDATION, {**RECOMMENDATION_OK, "title": f"r{n}"})
        whole = register()
        assert (len(whole["rows"]), whole["info"]["total_rows"], whole["warnings"]) == (5, 5, {})
        cut = register(max_results=2)
        assert [r["title"] for r in cut["rows"]] == ["r0", "r1"] and cut["info"]["total_rows"] == 5
        assert cut["warnings"]["rows_omitted"] == ["3 of 5 rows were left out; max_results is 2"]
        # A count is never cut.
        assert register("scope", max_results=2)["rows"][0]["value"] == 5


class TestProfile:
    @pytest.mark.spec("req-compliance-core-recommendation-pages-3")
    def test_the_header_is_the_register_row_plus_the_text_and_the_writer(self) -> None:
        fix = SplitFix()
        (row,) = profile(fix.first)["rows"]
        (listed, _other) = register()["rows"]
        assert {k: row[k] for k in listed} == listed
        for field in ("summary", "evidence", "instructions"):
            assert row[field] == RECOMMENDATION_OK[field]
        assert set(row) == {*listed, "summary", "evidence", "instructions", "evidence_html", "instructions_html", "writer"}
        # The grid records who wrote the creating batch; a write with no acting user records none.
        assert row["writer"] is None or isinstance(row["writer"], str)

    @pytest.mark.spec("req-compliance-core-recommendation-pages-3")
    def test_targets_findings_and_sets(self) -> None:
        fix = SplitFix()
        (target,) = profile(fix.first, "targets")["rows"]
        assert target == {
            "entity_id": str(fix.images[0].pk),
            "name": "image one",
            "type": ARTIFACT,
            "url": f"/object/{ARTIFACT}/{ARTIFACT}--{fix.images[0].pk}/",
        }
        findings = profile(fix.first, "findings")["rows"]
        assert [(f["name"], f["status"]) for f in findings] == [("finding 1", "open"), ("finding 2", "resolved")]
        assert findings[0]["url"] == f"/object/{FINDING}/{FINDING}--{fix.findings[0].pk}/"
        assert (findings[0]["vulnerability"], findings[0]["target"]) == (None, None)
        sets = profile(fix.first, "sets")["rows"]
        assert [(s["title"], s["recommendations"]) for s in sets] == [("All examplelib", 2), ("Team one's share", 1)]
        assert sets[1]["url"] == f"/compliance/recommendations?set_id={fix.owner.pk}"

    @pytest.mark.spec("req-compliance-core-recommendation-pages-3")
    def test_a_finding_shows_its_stored_status_its_vulnerability_and_where_it_was_found(self) -> None:
        fix = SplitFix()
        vulnerability = _node("compliance_core__compliance_vulnerability", {"vuln_id": "CVE-2099-0001"})
        withdrawn = _node(FINDING, {"source": "test", "source_key": "f9", "name": "finding 9", "status": "withdrawn"})
        create_edge(fix.first, withdrawn, RECOMMENDS)
        create_edge(withdrawn, vulnerability, "CONCERNS_COMPLIANCE_VULNERABILITY__compliance_core")
        create_edge(withdrawn, fix.images[1], "FOUND_ON_COMPLIANCE_TARGET__compliance_core")
        row = profile(fix.first, "findings")["rows"][-1]
        assert (row["name"], row["status"], row["vulnerability"], row["target"]) == ("finding 9", "withdrawn", "CVE-2099-0001", "image two")
        # Resolved and withdrawn findings are listed and counted, never hidden.
        (header,) = profile(fix.first)["rows"]
        assert (header["findings"], header["findings_open"], header["progress"]) == (3, 1, "1 of 3 open")

    @pytest.mark.spec("req-compliance-core-recommendation-pages-4")
    def test_evidence_and_instructions_are_returned_byte_for_byte(self) -> None:
        text = LOOKS_LIKE_MARKUP
        entity = _node(RECOMMENDATION, {**RECOMMENDATION_OK, "evidence": text, "instructions": "\n" + text})
        (row,) = profile(entity)["rows"]
        assert (row["evidence"], row["instructions"]) == (text, "\n" + text)
        assert row["evidence_html"] == verbatim_html(text) and "<script>" not in row["evidence_html"]
        assert row["evidence_html"].startswith("<pre><code>&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;b&gt;bold&lt;/b&gt;\n# heading")

    @pytest.mark.spec("req-compliance-core-recommendation-pages-4")
    @pytest.mark.parametrize("text", [LOOKS_LIKE_MARKUP, "\n" + LOOKS_LIKE_MARKUP, "\n\nleading blank lines", "plain", "<pre>nested</pre>", "&amp; &lt;"])
    def test_the_html_panel_shows_exactly_the_stored_characters_and_no_markup_of_theirs(self, text: str) -> None:
        """What core's html panel makes of the field: one pre element whose text is the stored text."""
        from html.parser import HTMLParser

        from tap_web.panels.html import html_context

        context = html_context({"field": "evidence_html", "features": ["code"], "max_bytes": 262144}, [{"evidence_html": verbatim_html(text)}])
        assert context["state"] == "ok", context

        class Read(HTMLParser):
            def __init__(self) -> None:
                super().__init__(convert_charrefs=True)
                self.tags: list[str] = []
                self.text = ""

            def handle_starttag(self, tag: str, attrs: Any) -> None:
                self.tags.append(tag)

            def handle_data(self, data: str) -> None:
                self.text += data

        read = Read()
        read.feed(str(context["content"]))
        read.close()
        # The text sits in code inside pre, so a parser that drops a line break after <pre> finds none to drop.
        assert read.tags == ["pre", "code"] and str(context["content"]).startswith("<pre><code>")
        assert read.text == text

    @pytest.mark.spec("req-compliance-core-recommendation-pages-4")
    def test_evidence_is_mounted_above_instructions_and_both_are_html_panels_on_the_escaped_fields(self) -> None:
        (page,) = [p["node"] for p in _nodes("page") if p["node"]["slug"] == "/compliance/recommendation"]
        order = [next(iter(col["rows"].values()))["panel-id"] for _, col in sorted(page["layout"]["columns"].items(), key=lambda kv: kv[1]["band"])]
        assert order.index("compliance-recommendation-evidence") + 1 == order.index("compliance-recommendation-instructions")
        panels = {p["node"]["slug"]: p["node"] for p in _nodes("panel")}
        for slug, field in (("compliance-recommendation-evidence", "evidence_html"), ("compliance-recommendation-instructions", "instructions_html")):
            assert panels[slug]["view"] == "tap_web/panels/html.html"
            assert panels[slug]["config"] == {"field": field, "features": ["code"], "max_bytes": 262144, "hide_header": False}

    @pytest.mark.spec("req-compliance-core-recommendation-pages-5")
    @pytest.mark.parametrize("view", PROFILE_VIEWS)
    def test_an_absent_malformed_unknown_or_retired_id_returns_no_rows(self, view: str) -> None:
        fix = SplitFix()
        retired = str(fix.second.pk)
        assert delete_node(fix.second.pk).success
        for bad in (None, "", "not-an-id", "00000000-0000-7000-8000-000000000000", str(fix.whole.pk), retired):
            inputs = {"view": view} if bad is None else {"view": view, "recommendation_id": bad}
            assert recommendation_profile(Search(), inputs, db_alias="default")["rows"] == []


class TestBundle:
    @pytest.mark.spec("req-compliance-core-recommendation-pages-5")
    def test_the_two_pages_are_at_their_addresses_only_the_list_is_listed_and_a_bad_id_gets_a_sentence(self) -> None:
        pages = {p["node"]["slug"]: p["node"] for p in _nodes("page")}
        assert set(pages) == {"/compliance/recommendations", "/compliance/recommendation"}
        assert "nav_weight" in pages["/compliance/recommendations"] and pages["/compliance/recommendations"].get("discoverable", True)
        assert pages["/compliance/recommendation"]["discoverable"] is False
        panels = {p["node"]["slug"]: p["node"] for p in _nodes("panel")}
        assert "/compliance/recommendations" in panels["compliance-recommendation-header"]["config"]["empty_text"]
        # No panel only describes the page: every panel reads a Search.
        assert not [p for p in panels.values() if p["view"] == "tap_web/panels/text_panel.html"]

    @pytest.mark.spec("req-compliance-core-recommendation-pages-1")
    def test_every_slot_has_its_panel_and_every_panel_one_search_of_these_runners(self) -> None:
        doc = _bundle()
        edges = [e["edge"] for batch in doc["batches"] for e in batch["edges"]]
        panels = {p["entity"]["entity_id"]: p["node"] for p in _nodes("panel")}
        searches = {s["entity"]["entity_id"]: s["node"] for s in _nodes("search")}
        for page in _nodes("page"):
            slots = sorted(row["panel-id"] for col in page["node"]["layout"]["columns"].values() for row in col["rows"].values())
            mounted = [e for e in edges if e["edge_type"] == "USES_PANEL" and e["from_entity_id"] == page["entity"]["entity_id"]]
            assert slots == sorted(e["properties"]["hotlink"]["value"] for e in mounted)
            assert slots == sorted(panels[e["to_entity_id"]]["slug"] for e in mounted)
        uses = [e for e in edges if e["edge_type"] == "USES_SEARCH"]
        assert sorted(e["from_entity_id"] for e in uses) == sorted(panels) and (len(panels), len(searches)) == (8, 6)
        runners = {"recommendation-register": (REGISTER_VIEWS, "set_id"), "recommendation-profile": (PROFILE_VIEWS, "recommendation_id")}
        for edge in uses:
            search = searches[edge["to_entity_id"]]
            scope, _, key = search["definition"]["runner_key"].partition(":")
            views, id_input = runners[key]
            properties = search["input_schema"]["properties"]
            assert scope == KEY and properties["view"]["default"] in views and id_input in properties
            # No required input and no default or ceiling on max_results: a page with no id says so in a sentence.
            assert "required" not in search["input_schema"]
            assert properties["max_results"] == {"type": "integer", "minimum": 1, "description": properties["max_results"]["description"]}

    @pytest.mark.spec("req-compliance-core-recommendation-pages-1")
    def test_every_panel_config_is_valid_for_its_core_panel_type(self) -> None:
        """A config core's panel refuses draws an error where the panel should be, so each is checked against core's schema."""
        import jsonschema

        from tap_web.panels.html.config import HTML_PANEL_CONFIG_SCHEMA
        from tap_web.panels.stat_card_panel import STAT_CARD_CONFIG_SCHEMA
        from tap_web.panels.table_panel import TABLE_CONFIG_SCHEMA

        schemas = {
            "tap_web/panels/html.html": HTML_PANEL_CONFIG_SCHEMA,
            "tap_web/panels/stat_card_panel.html": STAT_CARD_CONFIG_SCHEMA,
            "tap_web/panels/table_panel.html": TABLE_CONFIG_SCHEMA,
        }
        for panel in _nodes("panel"):
            jsonschema.validate(panel["node"]["config"], schemas[panel["node"]["view"]])

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_the_bundle_imports_twice_and_every_panel_field_is_one_its_search_returns(self) -> None:
        fix = SplitFix()
        for _ in range(2):
            result = grift_import(_bundle())
            assert result.success, result.errors
        doc = _bundle()
        edges = [e["edge"] for batch in doc["batches"] for e in batch["edges"] if e["edge"]["edge_type"] == "USES_SEARCH"]
        panels = {p["entity"]["entity_id"]: p["node"] for p in _nodes("panel")}
        for edge in edges:
            search = Search.objects.get(entity_id=edge["to_entity_id"])
            properties = search.input_schema["properties"]
            envelope = execute_search(search, {"recommendation_id": str(fix.first.pk)} if "recommendation_id" in properties else {})
            assert envelope["rows"], search.name
            returned = set(envelope["rows"][0])
            config = panels[edge["from_entity_id"]]["config"]
            wanted = {c["field"] for c in config.get("columns", [])} | {line["field"] for line in config.get("lines", [])}
            wanted |= {config[k] for k in ("title_field", "value_field", "field") if k in config}
            wanted |= {c["formatter_params"]["href_field"] for c in config.get("columns", []) if "href_field" in c.get("formatter_params", {})}
            tone = config.get("tone")
            wanted |= {tone["field"]} if isinstance(tone, dict) else set()
            assert wanted <= returned, (search.name, sorted(wanted - returned))

    @pytest.mark.spec("req-compliance-core-recommendation-pages-2")
    def test_the_list_has_the_five_columns_in_order_and_links_to_the_profile(self) -> None:
        (table,) = [p["node"] for p in _nodes("panel") if p["node"]["slug"] == "compliance-recommendations-register"]
        assert [c["field"] for c in table["config"]["columns"]] == ["title", "category", "targets", "progress", "sets"]
        title = table["config"]["columns"][0]
        assert title["formatter_params"]["href_template"] == "/compliance/recommendation?recommendation_id={data.entity_id}"
        assert table["config"]["row_url_template"] == "/compliance/recommendation?recommendation_id={entity_id}"
        assert (table["config"]["columns"][2]["empty_text"], table["config"]["columns"][4]["empty_text"]) == ("no targets", "in no set")

"""The exception register and profile: their two Search runners and the bundle that mounts them
(`req-compliance-core-exception-pages`).

The graphs are the coverage tests' own baseline (`Case`): one exception granting one instance that exempts one
vulnerability, is scoped to two anchors and covers one open finding. Each test changes one thing.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration
from tap_plugin.compliance_core.models.compliance_exception import _KIND_VALUES
from tap_plugin.compliance_core.searches.exception_register import (
    PROFILE_VIEWS,
    REGISTER_VIEWS,
    STATUSES,
    exception_profile,
    exception_register,
)

from tap_grid.grift import grift_import
from tap_grid.models import Search
from tap_grid.search import execute_search
from tap_grid.services import create_edge, delete_edge_by_entity, delete_node, replace_node

from .test_exception_coverage_searches import AS_OF, CC, COVERS, GRANTS, Case, _node, iso

KEY = "tap_plugin.compliance_core.searches.exception_register"
PACKAGE = Path(__file__).resolve().parent.parent
BUNDLE = PACKAGE / "grift" / "exception-pages.grift.json"

pytestmark = pytest.mark.django_db(transaction=True, databases=["default", "search_readonly"])


def register(view: str = "rows", **inputs: Any) -> list[dict[str, Any]]:
    return exception_register(Search(), {"view": view, "as_of": AS_OF.isoformat(), **inputs}, db_alias="default")["rows"]


def profile(case: Case, view: str = "header", **inputs: Any) -> list[dict[str, Any]]:
    given = {"exception_id": str(case.exc.pk), "view": view, "as_of": AS_OF.isoformat(), **inputs}
    return exception_profile(Search(), given, db_alias="default")["rows"]


def _bundle() -> dict[str, Any]:
    return json.loads(BUNDLE.read_text(encoding="utf-8"))


def _nodes(entity_type: str) -> list[dict[str, Any]]:
    return [n for batch in _bundle()["batches"] for n in batch["nodes"] if n["entity"]["entity_type"] == entity_type]


class TestRegister:
    @pytest.mark.spec("req-compliance-core-exception-pages-1")
    def test_both_runners_are_registered_from_the_manifest(self) -> None:
        from tap_grid.registry import get_search_runner

        assert get_search_runner(f"{KEY}:exception-register") is exception_register
        assert get_search_runner(f"{KEY}:exception-profile") is exception_profile

    @pytest.mark.spec("req-compliance-core-exception-pages-2")
    def test_one_row_per_exception_with_every_register_field(self) -> None:
        case = Case()
        (row,) = register()
        assert row == {
            "entity_id": str(case.exc.pk),
            "kind": "mitigated",
            "name": "rule-1",
            "source": "test",
            "source_key": "rule-1",
            "status": "active",
            "stored_status": "active",
            "status_shown": "active",
            "approver": None,
            "granted_at": iso(timedelta(days=-30)),
            "review_by": iso(timedelta(days=60)),
            "expires_at": iso(timedelta(days=90)),
            "days_left": 90,
            "findings_bound": 1,
            "findings_covered": 1,
            "instances": 1,
            "instances_held": 1,
            "instances_falsified": 0,
            "instances_never_checked": 0,
            "last_verified": iso(timedelta(hours=-1)),
        }
        json.dumps(row)

    @pytest.mark.spec("req-compliance-core-exception-pages-3")
    @pytest.mark.parametrize(
        ("exception", "status", "shown"),
        [
            ({"status": "revoked"}, "revoked", "revoked"),
            ({"status": "expired"}, "expired", "expired"),
            ({"expires_at": iso(timedelta(days=-1))}, "expired", "expired (stored active)"),
            ({"expires_at": iso(timedelta(0))}, "expired", "expired (stored active)"),
            ({"granted_at": None}, "not-granted", "not-granted (stored active)"),
            ({"granted_at": iso(timedelta(days=1))}, "not-granted", "not-granted (stored active)"),
            ({"status": "revoked", "expires_at": iso(timedelta(days=-1))}, "revoked", "revoked"),
            ({"expires_at": None}, "active", "active"),
        ],
        ids=["revoked", "stored expired", "past its date", "on its date", "no grant", "granted later", "revoked wins", "no expiry"],
    )
    def test_status_is_worked_out_from_the_dates_and_the_stored_value_shown_when_it_differs(
        self, exception: dict[str, Any], status: str, shown: str
    ) -> None:
        Case(exception=exception)
        (row,) = register()
        assert (row["status"], row["status_shown"], row["stored_status"]) == (status, shown, exception.get("status", "active"))

    @pytest.mark.spec("req-compliance-core-exception-pages-2")
    def test_days_left_counts_whole_days_and_goes_negative(self) -> None:
        Case(exception={"expires_at": iso(timedelta(hours=36))}, key="soon")
        Case(exception={"expires_at": iso(timedelta(hours=-1))}, key="past")
        Case(exception={"expires_at": None}, key="open")
        assert {r["name"]: r["days_left"] for r in register()} == {"rule-soon": 1, "rule-past": -1, "rule-open": None}

    @pytest.mark.spec("req-compliance-core-exception-pages-2")
    def test_instances_are_counted_by_their_last_check_and_an_uncovered_finding_is_bound_not_covered(self) -> None:
        case = Case(instance={"outcome": "falsified"})
        never = _node(f"{CC}exception_instance", {"source": "test", "source_key": "rule-1/never", "name": "never", "anchor_count": 1})
        create_edge(case.exc, never, GRANTS)
        (row,) = register()
        assert (row["instances"], row["instances_held"], row["instances_falsified"], row["instances_never_checked"]) == (2, 0, 1, 1)
        assert (row["findings_bound"], row["findings_covered"]) == (1, 0)
        assert row["last_verified"] == iso(timedelta(hours=-1))

    @pytest.mark.spec("req-compliance-core-exception-pages-2")
    def test_an_exception_with_no_instance_is_a_row_of_zeros_and_a_retired_one_is_no_row(self) -> None:
        bare = _node(f"{CC}exception", {"source": "test", "source_key": "bare", "name": "bare"})
        gone = Case(key="gone")
        assert delete_node(gone.exc.pk, cascade="contained").success
        (row,) = register()
        assert row["entity_id"] == str(bare.pk) and row["kind"] is None and row["last_verified"] is None
        assert (row["instances"], row["findings_bound"], row["findings_covered"]) == (0, 0, 0)
        assert row["status"] == "not-granted"

    @pytest.mark.spec("req-compliance-core-exception-pages-2")
    def test_a_cut_list_says_how_many_rows_it_left_out_and_the_counts_are_never_cut(self) -> None:
        for key in ("a", "b", "c"):
            Case(key=key)
        cut = exception_register(Search(), {"as_of": AS_OF.isoformat(), "max_results": 2}, db_alias="default")
        assert [r["name"] for r in cut["rows"]] == ["rule-a", "rule-b"]
        assert cut["info"] == {"row_count": 2, "total_rows": 3}
        assert cut["warnings"] == {"rows_omitted": ["1 of 3 rows were left out; max_results is 2"]}
        whole = exception_register(Search(), {"as_of": AS_OF.isoformat()}, db_alias="default")
        assert whole["info"] == {"row_count": 3, "total_rows": 3} and whole["warnings"] == {}
        assert sum(r["value"] for r in register("counts_status", max_results=1)) == 3

    @pytest.mark.spec("req-compliance-core-exception-pages-4")
    def test_counts_by_kind_list_every_kind_and_the_ones_that_state_none(self) -> None:
        Case(key="a")
        Case(key="b", exception={"kind": "accepted-risk"})
        Case(key="c", exception={"kind": None})
        rows = register("counts_kind")
        assert [r["key"] for r in rows] == [*_KIND_VALUES, "not stated"]
        assert {r["key"]: r["value"] for r in rows if r["value"]} == {"mitigated": 1, "accepted-risk": 1, "not stated": 1}
        assert next(r["label"] for r in rows if r["key"] == "accepted-risk") == "Accepted risk"

    @pytest.mark.spec("req-compliance-core-exception-pages-4")
    def test_counts_by_status_use_the_effective_status(self) -> None:
        Case(key="a")
        Case(key="b", exception={"expires_at": iso(timedelta(days=-1))})
        Case(key="c", exception={"status": "revoked"})
        rows = register("counts_status")
        assert [r["key"] for r in rows] == list(STATUSES)
        assert {r["key"]: r["value"] for r in rows} == {"active": 1, "not-granted": 0, "expired": 1, "revoked": 1}

    @pytest.mark.spec("req-compliance-core-exception-pages-4")
    def test_review_due_counts_active_exceptions_inside_the_window_and_says_how_many_are_overdue(self) -> None:
        Case(key="far")  # review in 60 days
        Case(key="soon", exception={"review_by": iso(timedelta(days=30))})
        Case(key="late", exception={"review_by": iso(timedelta(days=-2))})
        Case(key="none", exception={"review_by": None})
        Case(key="dead", exception={"review_by": iso(timedelta(days=1)), "status": "revoked"})
        due, falsified = register("counts_attention")
        assert (due["key"], due["label"], due["value"], due["detail"]) == ("review-due", "Review due in 30 days", 2, "1 already overdue")
        assert (falsified["key"], falsified["value"]) == ("falsified", 0)
        (wider, _) = register("counts_attention", review_window_days=90)
        assert (wider["label"], wider["value"]) == ("Review due in 90 days", 3)

    @pytest.mark.spec("req-compliance-core-exception-pages-4")
    def test_falsified_counts_exceptions_not_instances(self) -> None:
        case = Case(instance={"outcome": "falsified"})
        second = _node(
            f"{CC}exception_instance",
            {"source": "test", "source_key": "rule-1/2", "name": "two", "anchor_count": 1, "outcome": "falsified", "verified_at": iso(timedelta(hours=-2))},
        )
        create_edge(case.exc, second, GRANTS)
        Case(key="fine")
        assert register("counts_attention")[1]["value"] == 1

    @pytest.mark.spec("req-compliance-core-exception-pages-1")
    @pytest.mark.parametrize(
        ("inputs", "message"),
        [
            ({"view": "everything"}, "view must be one of"),
            ({"review_window_days": 0}, "review_window_days"),
            ({"review_window_days": True}, "review_window_days"),
            ({"as_of": "2026-10-20"}, "as_of"),
            ({"max_results": 0}, "max_results"),
            ({"entity_id": "01a2686d-eabb-70a1-9000-5ec4beb863e0"}, "unknown input entity_id"),
        ],
    )
    def test_a_bad_input_is_refused_by_name(self, inputs: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            exception_register(Search(), inputs, db_alias="default")


class TestProfile:
    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_the_header_is_the_register_row_plus_the_decision_text(self) -> None:
        case = Case(exception={"kind": "not-affected", "justification": "component-not-present", "description": "Not shipped.", "approver": "ciso"})
        Case(key="other")
        (row,) = profile(case)
        assert row["entity_id"] == str(case.exc.pk) and row["name"] == "rule-1"
        assert (row["justification"], row["description"], row["approver"], row["verify_within_hours"]) == (
            "component-not-present",
            "Not shipped.",
            "ciso",
            24,
        )
        assert row["findings_covered"] == 1 and row["status_shown"] == "active"

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_instances_name_the_vulnerability_the_scope_and_the_last_check(self) -> None:
        case = Case()
        (row,) = profile(case, "instances")
        assert row == {
            "entity_id": str(case.inst.pk),
            "name": "rule-1 CVE-1",
            "vulnerability": case.vuln.name,
            "vulnerability_id": str(case.vuln.pk),
            "scope": "a1-1, a2-1",
            "anchors": 2,
            "anchor_count": 2,
            "outcome": "held",
            "verified_at": iso(timedelta(hours=-1)),
            "fresh": True,
            "fresh_shown": "yes",
            "detail": None,
        }

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_a_never_checked_instance_says_so_and_a_stale_check_is_not_fresh(self) -> None:
        never = Case(key="n", instance={"outcome": None, "verified_at": None})
        stale = Case(key="s", instance={"verified_at": iso(timedelta(hours=-25))})
        assert [(r["outcome"], r["verified_at"], r["fresh"]) for r in profile(never, "instances")] == [("never checked", None, False)]
        assert [(r["outcome"], r["fresh"]) for r in profile(stale, "instances")] == [("held", False)]

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_findings_carry_the_coverage_rules_verdict_and_a_closed_finding_is_listed_unjudged(self) -> None:
        case = Case(instance={"outcome": "falsified"})
        closed = _node(f"{CC}finding", {"source": "test", "source_key": "old", "name": "old", "status": "resolved"})
        create_edge(case.inst, closed, COVERS)
        rows = {r["name"]: r for r in profile(case, "findings")}
        assert rows["f1"] == {
            "entity_id": str(case.finding.pk),
            "name": "f1",
            "finding_status": "open",
            "covered": False,
            "covered_shown": "no",
            "reason": "condition 4: instance outcome is held",
            "instance": "rule-1 CVE-1",
        }
        assert (rows["old"]["covered"], rows["old"]["covered_shown"]) == (None, "not judged")
        assert (rows["old"]["reason"], rows["old"]["finding_status"]) == ("finding is not open", "resolved")

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_a_covered_finding_reads_covered(self) -> None:
        case = Case()
        (row,) = profile(case, "findings")
        assert (row["covered"], row["reason"]) == (True, "covered")

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_two_exceptions_that_cover_one_finding_are_each_credited_with_it(self) -> None:
        """The coverage runner names one covering instance per finding; each exception's page reads its own."""
        first, second = Case(key="a"), Case(key="b")
        create_edge(second.inst, first.finding, COVERS)
        create_edge(second.inst, first.vuln, "EXEMPTS_COMPLIANCE_VULNERABILITY__compliance_core")  # now exempts two: covers nothing
        third = Case(key="c")
        assert delete_edge_by_entity(str(third.exempts.entity_id), reason="operator").success
        create_edge(third.inst, first.vuln, "EXEMPTS_COMPLIANCE_VULNERABILITY__compliance_core")
        create_edge(third.inst, first.finding, COVERS)
        by_name = {r["name"]: r for r in register()}
        # rule-a and rule-c each cover finding fa with an instance of their own; rule-b's instance fails condition 3.
        assert (by_name["rule-a"]["findings_covered"], by_name["rule-c"]["findings_covered"]) == (1, 1)
        assert (by_name["rule-b"]["findings_bound"], by_name["rule-b"]["findings_covered"]) == (2, 0)
        seen = {r["name"]: (r["covered"], r["reason"], r["instance"]) for r in profile(third, "findings")}
        assert seen["fa"] == (True, "covered", "rule-c CVE-c")
        mine = {r["name"]: (r["covered"], r["reason"]) for r in profile(second, "findings")}
        assert mine["fa"] == (False, "condition 3: finding concerns the exempted vulnerability")

    @pytest.mark.spec("req-compliance-core-exception-pages-6")
    @pytest.mark.parametrize("view", PROFILE_VIEWS)
    @pytest.mark.parametrize("exception_id", ["01a2686d-eabb-70a1-9000-5ec4beb863e0", "not-an-id", "", None])
    def test_an_id_that_names_no_exception_is_no_rows_in_every_view(self, view: str, exception_id: str | None) -> None:
        Case()
        out = exception_profile(Search(), {"exception_id": exception_id, "view": view}, db_alias="default")
        assert out["rows"] == []

    @pytest.mark.spec("req-compliance-core-exception-pages-6")
    def test_a_retired_exception_is_no_rows_and_an_id_that_is_not_text_is_refused(self) -> None:
        case = Case()
        assert delete_node(case.exc.pk, cascade="contained").success
        assert profile(case) == []
        assert exception_profile(Search(), {}, db_alias="default")["rows"] == []
        with pytest.raises(ValueError, match="exception_id must be a string"):
            exception_profile(Search(), {"exception_id": 7}, db_alias="default")
        with pytest.raises(ValueError, match="unknown input entity_id"):
            exception_profile(Search(), {"entity_id": str(case.exc.pk)}, db_alias="default")

    @pytest.mark.spec("req-compliance-core-exception-pages-5")
    def test_a_finding_past_the_coverage_runners_ceiling_is_still_counted_and_judged(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The pages read every coverage row: with the runner's ceiling at one row, both findings keep their verdict."""
        from tap_plugin.compliance_core.searches import exception_coverage
        from tap_plugin.compliance_core.searches import exception_register as pages

        case = Case()
        second = _node(f"{CC}finding", {"source": "test", "source_key": "f1b", "name": "f1b"})
        create_edge(case.inst, second, COVERS)
        create_edge(second, case.vuln, "CONCERNS_COMPLIANCE_VULNERABILITY__compliance_core")
        capped = exception_coverage.finding_exception_coverage(Search(), {"as_of": AS_OF.isoformat(), "max_results": 1}, db_alias="default")
        assert len(capped["rows"]) == 1
        # Were the pages to read through the runner at its ceiling, the second finding would have no verdict.
        seen: list[int] = []
        real = pages.coverage_verdicts
        monkeypatch.setattr(pages, "coverage_verdicts", lambda *a, **kw: seen.append(len(rows := real(*a, **kw))) or rows)
        (row,) = register()
        assert (row["findings_bound"], row["findings_covered"]) == (2, 2)
        assert {r["name"]: (r["covered"], r["reason"]) for r in profile(case, "findings")} == {"f1": (True, "covered"), "f1b": (True, "covered")}
        assert seen == [2, 2]


class TestBundle:
    @pytest.mark.spec("req-compliance-core-exception-pages-7")
    def test_the_two_pages_are_at_their_ruled_addresses_and_only_the_register_is_listed(self) -> None:
        pages = {p["node"]["slug"]: p["node"] for p in _nodes("page")}
        assert set(pages) == {"/compliance/exceptions", "/compliance/exception"}
        assert "nav_weight" in pages["/compliance/exceptions"] and pages["/compliance/exceptions"].get("discoverable", True)
        assert pages["/compliance/exception"]["discoverable"] is False

    @pytest.mark.spec("req-compliance-core-exception-pages-7")
    def test_every_slot_has_its_panel_and_every_panel_one_search_of_these_runners(self) -> None:
        doc = _bundle()
        edges = [e["edge"] for batch in doc["batches"] for e in batch["edges"]]
        panels = {p["entity"]["entity_id"]: p["node"] for p in _nodes("panel")}
        searches = {s["entity"]["entity_id"]: s["node"] for s in _nodes("search")}
        for page in _nodes("page"):
            slots = sorted(row["panel-id"] for col in page["node"]["layout"]["columns"].values() for row in col["rows"].values())
            mounted = sorted(
                e["properties"]["hotlink"]["value"]
                for e in edges
                if e["edge_type"] == "USES_PANEL" and e["from_entity_id"] == page["entity"]["entity_id"]
            )
            assert slots == mounted
            assert slots == sorted(panels[e["to_entity_id"]]["slug"] for e in edges if e["edge_type"] == "USES_PANEL" and e["from_entity_id"] == page["entity"]["entity_id"])
        uses = [e for e in edges if e["edge_type"] == "USES_SEARCH"]
        reading = {i for i, p in panels.items() if p["view"] != "tap_web/panels/text_panel.html"}
        assert sorted(e["from_entity_id"] for e in uses) == sorted(reading) and (len(reading), len(panels)) == (7, 9)
        runners = {"exception-register": REGISTER_VIEWS, "exception-profile": PROFILE_VIEWS}
        for edge in uses:
            search = searches[edge["to_entity_id"]]
            scope, _, key = search["definition"]["runner_key"].partition(":")
            assert scope == KEY and search["input_schema"]["properties"]["view"]["default"] in runners[key]
            assert ("exception_id" in search["input_schema"]["properties"]) == (key == "exception-profile")
            # No required input: a page opened with no id says so in a sentence, where a required one is a refusal.
            assert "required" not in search["input_schema"]

    @pytest.mark.spec("req-compliance-core-exception-pages-7")
    def test_the_bundle_imports_twice_and_every_panel_field_is_one_its_search_returns(self) -> None:
        case = Case(exception={"approver": "ciso", "description": "why"})
        for _ in range(2):
            result = grift_import(_bundle())
            assert result.success, result.errors
        doc = _bundle()
        edges = [e["edge"] for batch in doc["batches"] for e in batch["edges"] if e["edge"]["edge_type"] == "USES_SEARCH"]
        panels = {p["entity"]["entity_id"]: p["node"] for p in _nodes("panel")}
        for edge in edges:
            search = Search.objects.get(entity_id=edge["to_entity_id"])
            envelope = execute_search(search, {"exception_id": str(case.exc.pk)} if "exception_id" in search.input_schema["properties"] else {})
            assert envelope["rows"], search.name
            returned = set(envelope["rows"][0])
            config = panels[edge["from_entity_id"]]["config"]
            wanted = {c["field"] for c in config.get("columns", [])} | {line["field"] for line in config.get("lines", [])}
            wanted |= {config[k] for k in ("title_field", "value_field") if k in config}
            tone = config.get("tone")
            wanted |= {tone["field"]} if isinstance(tone, dict) else set()
            assert wanted <= returned, (search.name, sorted(wanted - returned))

    @pytest.mark.spec("req-compliance-core-exception-pages-8")
    def test_the_register_table_has_the_ruled_columns_in_order_and_links_to_the_profile(self) -> None:
        (table,) = [p["node"] for p in _nodes("panel") if p["node"]["slug"] == "compliance-exceptions-register"]
        assert [c["field"] for c in table["config"]["columns"]] == [
            "kind",
            "name",
            "source_key",
            "status_shown",
            "approver",
            "granted_at",
            "review_by",
            "expires_at",
            "days_left",
            "findings_covered",
            "instances_held",
            "instances_falsified",
            "instances_never_checked",
            "last_verified",
            "source",
        ]
        name = table["config"]["columns"][1]
        assert name["formatter_params"]["href_template"] == "/compliance/exception?exception_id={data.entity_id}"
        assert table["config"]["row_url_template"] == "/compliance/exception?exception_id={entity_id}"
        # Every status the runner can show has a tone, so none reads as plain text by accident.
        tones = table["config"]["columns"][3]["formatter_params"]["tones"]
        shown = set(STATUSES) | {f"{s} (stored {t})" for s in STATUSES for t in ("active", "expired", "revoked") if s != t}
        assert set(tones) == shown

    @pytest.mark.spec("req-compliance-core-exception-pages-3")
    def test_replacing_the_stored_status_does_not_change_what_the_dates_say(self) -> None:
        case = Case(exception={"expires_at": iso(timedelta(days=-1))})
        payload = {"source": "test", "source_key": "rule-1", "name": "rule-1", "kind": "mitigated", "status": "expired"}
        assert replace_node(case.exc.pk, {**payload, "granted_at": iso(timedelta(days=-30)), "expires_at": iso(timedelta(days=-1))}).success
        (row,) = register()
        assert (row["status"], row["status_shown"]) == ("expired", "expired")

"""The recommendation list and one recommendation in full, as `module` Search runners
(`req-compliance-core-recommendation-pages`).

Both read what the grid holds and write nothing. They read under the rules Gryphon applies
(``tap_grid.gryphon.read_scope``), so a retired node or edge contributes nothing. A recommendation has no
status: progress is counted from the stored status of the findings it points at. An input neither runner reads is
refused by name.

``recommendation-register`` inputs: ``set_id`` (optional), ``view`` (default ``rows``), ``max_results`` (optional,
1 or more; absent returns every row).

- ``set_id`` absent or empty: every live recommendation. ``set_id`` given: only the members of that set; one that
  is not an id, or names no live set, returns no rows.
- ``rows``: one row per live recommendation. ``entity_id``, ``title``, ``category``, ``targets`` (the names of its
  live targets, null with none), ``target_count``, ``findings`` (live findings it points at), ``findings_open``,
  ``progress`` (``3 of 14 open``, ``all 14 resolved`` or ``no findings linked``), ``progress_key`` (``open``,
  ``done`` or ``none``), ``sets`` (the titles of the live sets that include it, null with none), ``set_count``,
  ``created_at``.
- ``scope``: one row saying what the list is showing. ``key`` (``all``, ``set`` or ``no-set``), ``label`` (``All
  recommendations``, the set's title, or ``No such set``), ``summary`` (the set's; null for all; a sentence saying so for a ``set_id`` that names no live set), ``value`` (how many
  recommendations the list holds).

``recommendation-profile`` inputs: ``recommendation_id``, ``view`` (default ``header``), ``max_results``. An id that
is absent, is not an id, or names no live recommendation returns no rows in every view.

- ``header``: one row. The register row's fields plus ``summary``, ``evidence``, ``instructions`` (each exactly as
  stored), ``writer`` (who wrote the batch that created it, null when the grid recorded none), and ``evidence_html``
  and ``instructions_html``: the same text with ``&``, ``<`` and ``>`` escaped inside one ``pre`` and ``code`` element, for a panel
  that shows HTML, so the page shows the stored characters and renders none of them.
- ``targets``: one row per live target. ``entity_id``, ``name``, ``type``, ``url`` (its own page).
- ``findings``: one row per live finding it points at, whatever its status. ``entity_id``, ``name``, ``status`` (as
  stored), ``vulnerability`` and ``target`` (names, null with none), ``url``.
- ``sets``: one row per live set that includes it. ``entity_id``, ``title``, ``recommendations`` (its live members),
  ``url`` (the list filtered to that set).

``max_results`` cuts the rows a view returns and never a count: a cut list carries ``info.total_rows`` and a
``rows_omitted`` warning naming how many were left out.
"""

from __future__ import annotations

from collections import defaultdict
from html import escape
from typing import Any
from uuid import UUID

from tap_grid.gryphon import read_scope
from tap_grid.models import Batch, Search

from ..models.compliance_finding import ComplianceFinding
from ..models.compliance_recommendation import ComplianceRecommendation
from ..models.compliance_recommendation_set import ComplianceRecommendationSet
from .exception_coverage import CONCERNS_EDGE, _envelope, _pairs
from .exception_register import _iso, _known, _view

RECOMMENDS_EDGE = "RECOMMENDED_FOR_COMPLIANCE_FINDING__compliance_core"
TARGET_EDGE = "SCOPED_TO_COMPLIANCE_RECOMMENDATION_TARGET__compliance_core"
INCLUDES_EDGE = "INCLUDES_COMPLIANCE_RECOMMENDATION__compliance_core"
FOUND_ON_EDGE = "FOUND_ON_COMPLIANCE_TARGET__compliance_core"

REGISTER_VIEWS = ("rows", "scope")
PROFILE_VIEWS = ("header", "targets", "findings", "sets")
REGISTER_INPUTS = frozenset({"set_id", "view", "max_results"})
PROFILE_INPUTS = frozenset({"recommendation_id", "view", "max_results"})

REGISTER_PATH = "/compliance/recommendations"
ALL_LABEL = "All recommendations"
NO_SET_LABEL = "No such set"
NO_SET_SUMMARY = "The set_id in the address names no live recommendation set."


def verbatim_html(text: str) -> str:
    """``text`` as one ``pre`` element that shows exactly its characters and renders none of them.

    ``&``, ``<`` and ``>`` are escaped, so nothing in the text is markup. The text sits in a ``code`` element inside
    the ``pre`` because an HTML parser drops a line break that directly follows ``<pre>``: with ``code`` between
    them, a text that starts with a line break keeps it.

    WORKAROUND(unified-systems-com/tap#2152): core has no panel that shows a stored text field verbatim with a copy
    button, so the page shows this field in an html panel. That panel refuses a document over 262,144 bytes; the
    plain field beside this one always carries the whole text.
    """
    return f"<pre><code>{escape(text, quote=False)}</code></pre>"


def _limit(inputs: dict[str, Any]) -> int | None:
    """``max_results`` when the caller gave one. Absent returns every row: these lists page, they do not refuse."""
    limit = inputs.get("max_results")
    if limit is None:
        return None
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("max_results must be an integer of 1 or more")
    return limit


def _listed(everything: list[dict[str, Any]], limit: int | None) -> dict[str, Any]:
    """The first ``limit`` rows and a warning naming how many were left out: a cut list must never read as whole."""
    envelope = _envelope(everything if limit is None else everything[:limit])
    envelope["info"]["total_rows"] = len(everything)
    if limit is not None and len(everything) > limit:
        envelope["warnings"]["rows_omitted"] = [f"{len(everything) - limit} of {len(everything)} rows were left out; max_results is {limit}"]
    return envelope


def _id(inputs: dict[str, Any], name: str) -> str | None:
    """The id input ``name``: None when absent or empty, "" when it is not an id, else its canonical text."""
    value = inputs.get(name)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string: an entity id")
    try:
        return str(UUID(value))
    except ValueError:
        # Not an id at all names nothing, the same answer as an id that names nothing.
        return ""


def _spine(entity_ids: set[str], *, db_alias: str) -> dict[str, Any]:
    """Live spine rows of any type, by id: a target is whatever a producer's world offers."""
    return {str(row.pk): row for row in read_scope.refetch_nodes(read_scope.DEFAULT_SCOPE, entity_ids, db_alias=db_alias)}


def _by_source(edge_type: str, source_ids: list[str], *, db_alias: str, **filters: Any) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for source, target in _pairs(edge_type, db_alias=db_alias, from_entity_id__in=source_ids, **filters):
        out[source].add(target)
    return out


def _members(set_id: str, *, db_alias: str) -> set[str]:
    return {
        member
        for _set, member in _pairs(
            INCLUDES_EDGE,
            db_alias=db_alias,
            from_entity_id=set_id,
            to_entity__entity_type=ComplianceRecommendation.ENTITY_TYPE,
        )
    }


def _live_set(set_id: str, *, db_alias: str) -> ComplianceRecommendationSet | None:
    if not set_id:
        return None
    relation = read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceRecommendationSet, db_alias=db_alias)
    return relation.filter(entity_id=set_id).first()


def _progress(total: int, still_open: int) -> tuple[str, str]:
    """What the linked findings say, in words, and a key a tone can hang on. Nothing is set by this."""
    if total == 0:
        return "no findings linked", "none"
    if still_open == 0:
        return f"all {total} resolved", "done"
    return f"{still_open} of {total} open", "open"


def _rows(recommendations: list[ComplianceRecommendation], *, db_alias: str) -> list[dict[str, Any]]:
    ids = [str(r.entity_id) for r in recommendations]
    targets = _by_source(TARGET_EDGE, ids, db_alias=db_alias)
    findings = _by_source(RECOMMENDS_EDGE, ids, db_alias=db_alias, to_entity__entity_type=ComplianceFinding.ENTITY_TYPE)
    in_sets: dict[str, set[str]] = defaultdict(set)
    for set_id, member in _pairs(
        INCLUDES_EDGE,
        db_alias=db_alias,
        to_entity_id__in=ids,
        from_entity__entity_type=ComplianceRecommendationSet.ENTITY_TYPE,
    ):
        in_sets[member].add(set_id)
    finding_ids = sorted({f for fs in findings.values() for f in fs})
    open_ids = {
        str(pk)
        for pk in read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceFinding, db_alias=db_alias)
        .filter(entity_id__in=finding_ids, status="open")
        .values_list("entity_id", flat=True)
    }
    spine = _spine({t for ts in (*targets.values(), *in_sets.values()) for t in ts} | set(ids), db_alias=db_alias)
    rows = []
    for recommendation in recommendations:
        rid = str(recommendation.entity_id)
        target_names = sorted(spine[t].name for t in targets.get(rid, set()) if t in spine)
        set_names = sorted(spine[s].name for s in in_sets.get(rid, set()) if s in spine)
        linked = findings.get(rid, set())
        still_open = len(linked & open_ids)
        progress, progress_key = _progress(len(linked), still_open)
        rows.append(
            {
                "entity_id": rid,
                "title": recommendation.title,
                "category": recommendation.category,
                "targets": ", ".join(target_names) or None,
                "target_count": len(target_names),
                "findings": len(linked),
                "findings_open": still_open,
                "progress": progress,
                "progress_key": progress_key,
                "sets": ", ".join(set_names) or None,
                "set_count": len(set_names),
                "created_at": _iso(spine[rid].created_at) if rid in spine else None,
            }
        )
    rows.sort(key=lambda r: (r["title"], r["entity_id"]))
    return rows


def _listing(set_id: str | None, *, db_alias: str) -> tuple[list[ComplianceRecommendation], ComplianceRecommendationSet | None]:
    """The recommendations the list holds for ``set_id``, and the live set when one was named."""
    relation = read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceRecommendation, db_alias=db_alias)
    if set_id is None:
        return list(relation), None
    chosen = _live_set(set_id, db_alias=db_alias)
    if chosen is None:
        return [], None
    return list(relation.filter(entity_id__in=sorted(_members(set_id, db_alias=db_alias)))), chosen


def recommendation_register(search: Search, inputs: dict[str, Any], *, db_alias: str, layer: str = "full") -> dict[str, Any]:
    """Every live recommendation as a row, or only one set's members, and what the list is showing.

    req-compliance-core-recommendation-pages
    """
    _known(inputs, REGISTER_INPUTS)
    view = _view(inputs, REGISTER_VIEWS)
    limit = _limit(inputs)
    set_id = _id(inputs, "set_id")
    recommendations, chosen = _listing(set_id, db_alias=db_alias)
    if view == "rows":
        return _listed(_rows(recommendations, db_alias=db_alias), limit)
    if set_id is None:
        scope = {"key": "all", "label": ALL_LABEL, "summary": None}
    elif chosen is None:
        scope = {"key": "no-set", "label": NO_SET_LABEL, "summary": NO_SET_SUMMARY}
    else:
        scope = {"key": "set", "label": chosen.title, "summary": chosen.summary}
    return _envelope([{**scope, "value": len(recommendations)}])


def _writer(recommendation: ComplianceRecommendation, *, db_alias: str) -> str | None:
    """Who wrote the batch that created the recommendation, as the grid recorded it; None when it recorded none."""
    first = (
        type(recommendation)
        .history.using(db_alias)
        .filter(entity_id=recommendation.entity_id)
        .order_by("history_date", "history_id")
        .values_list("batch_id", flat=True)
        .first()
    )
    if not first:
        return None
    identity = Batch.objects.using(db_alias).filter(entity_id=first).values_list("write_identity", flat=True).first()
    if not isinstance(identity, dict):
        return None
    if identity.get("kind") == "collector":
        return f"{identity.get('plugin')}:{identity.get('collector')}"
    if identity.get("kind") == "user":
        return f"user {identity.get('user')}"
    return None


def _target_rows(recommendation_id: str, *, db_alias: str) -> list[dict[str, Any]]:
    targets = _by_source(TARGET_EDGE, [recommendation_id], db_alias=db_alias).get(recommendation_id, set())
    rows = [
        {"entity_id": pk, "name": row.name, "type": row.entity_type, "url": _object_url(row)}
        for pk, row in _spine(targets, db_alias=db_alias).items()
    ]
    rows.sort(key=lambda r: (r["name"], r["entity_id"]))
    return rows


def _object_url(row: Any) -> str:
    """The node's own page: core's object viewer."""
    return f"/object/{row.entity_type}/{row.entity_type}--{row.pk}/"


def _finding_rows(recommendation_id: str, *, db_alias: str) -> list[dict[str, Any]]:
    linked = sorted(
        _by_source(
            RECOMMENDS_EDGE, [recommendation_id], db_alias=db_alias, to_entity__entity_type=ComplianceFinding.ENTITY_TYPE
        ).get(recommendation_id, set())
    )
    findings = list(
        read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceFinding, db_alias=db_alias).filter(entity_id__in=linked)
    )
    ids = [str(f.entity_id) for f in findings]
    concerns = _by_source(CONCERNS_EDGE, ids, db_alias=db_alias)
    found_on = _by_source(FOUND_ON_EDGE, ids, db_alias=db_alias)
    spine = _spine({t for ts in (*concerns.values(), *found_on.values()) for t in ts}, db_alias=db_alias)

    def names(of: set[str]) -> str | None:
        return ", ".join(sorted(spine[t].name for t in of if t in spine)) or None

    rows = [
        {
            "entity_id": (fid := str(finding.entity_id)),
            "name": finding.name,
            "status": finding.status,
            "vulnerability": names(concerns.get(fid, set())),
            "target": names(found_on.get(fid, set())),
            "url": f"/object/{ComplianceFinding.ENTITY_TYPE}/{ComplianceFinding.ENTITY_TYPE}--{fid}/",
        }
        for finding in findings
    ]
    rows.sort(key=lambda r: (r["name"], r["entity_id"]))
    return rows


def _set_rows(recommendation_id: str, *, db_alias: str) -> list[dict[str, Any]]:
    set_ids = sorted(
        set_id
        for set_id, _member in _pairs(
            INCLUDES_EDGE,
            db_alias=db_alias,
            to_entity_id=recommendation_id,
            from_entity__entity_type=ComplianceRecommendationSet.ENTITY_TYPE,
        )
    )
    sets = read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceRecommendationSet, db_alias=db_alias).filter(
        entity_id__in=set_ids
    )
    rows = [
        {
            "entity_id": (sid := str(each.entity_id)),
            "title": each.title,
            "recommendations": len(_listing(sid, db_alias=db_alias)[0]),
            "url": f"{REGISTER_PATH}?set_id={sid}",
        }
        for each in sets
    ]
    rows.sort(key=lambda r: (r["title"], r["entity_id"]))
    return rows


def recommendation_profile(search: Search, inputs: dict[str, Any], *, db_alias: str, layer: str = "full") -> dict[str, Any]:
    """One recommendation: its text, the things it changes, the findings it points at, or the sets that include it.

    req-compliance-core-recommendation-pages
    """
    _known(inputs, PROFILE_INPUTS)
    view = _view(inputs, PROFILE_VIEWS)
    limit = _limit(inputs)
    recommendation_id = _id(inputs, "recommendation_id")
    recommendation = (
        read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceRecommendation, db_alias=db_alias)
        .filter(entity_id=recommendation_id)
        .first()
        if recommendation_id
        else None
    )
    if recommendation is None or not recommendation_id:
        return _envelope([])
    if view == "header":
        (row,) = _rows([recommendation], db_alias=db_alias)
        row.update(
            summary=recommendation.summary,
            evidence=recommendation.evidence,
            instructions=recommendation.instructions,
            evidence_html=verbatim_html(recommendation.evidence),
            instructions_html=verbatim_html(recommendation.instructions),
            writer=_writer(recommendation, db_alias=db_alias),
        )
        return _envelope([row])
    if view == "targets":
        return _listed(_target_rows(recommendation_id, db_alias=db_alias), limit)
    if view == "findings":
        return _listed(_finding_rows(recommendation_id, db_alias=db_alias), limit)
    return _listed(_set_rows(recommendation_id, db_alias=db_alias), limit)

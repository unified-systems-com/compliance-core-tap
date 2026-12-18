"""The exception register and one exception's profile, as `module` Search runners
(`req-compliance-core-exception-pages`).

Both read what the grid holds about exceptions and compute the rest when asked: nothing here is stored, and neither
runner writes. They read under the rules Gryphon applies (``tap_grid.gryphon.read_scope``), so a tombstoned node or
edge contributes nothing. Whether a finding is covered is not decided here: it is asked of ``coverage_verdicts``,
the code behind ``finding-exception-coverage`` (``req-compliance-core-exception-coverage``) and the one place that
rule lives. It is read in full, so the runner's row ceiling never hides a finding, and per instance, so an exception
is credited with a finding exactly when one of its OWN instances covers it: two exceptions can cover one finding, and
both then count it. An input neither runner reads is refused by name.

**Effective status.** A stored ``status`` of ``active`` is a producer's claim, and the dates can contradict it. The
status these runners report is worked out at ``as_of``, in this order: ``revoked`` when the stored status says so;
``expired`` when the stored status says so or ``expires_at`` is at or before ``as_of``; ``not-granted`` when
``granted_at`` is unset or after ``as_of``; otherwise ``active``. The stored value rides beside it, and
``status_shown`` names both when they differ.

``exception-register`` inputs: ``view`` (default ``rows``), ``as_of`` (optional ISO date-time with a UTC offset;
default now), ``review_window_days`` (1 or more, default 30), ``max_results`` (1 to 5000, default 1000).

- ``rows``: one row per live exception, at most ``max_results`` of them; when more exist, ``info.total_rows`` says
  how many and ``warnings.rows_omitted`` says how many were left out. The counts below are never cut. ``entity_id``, ``kind``, ``name``, ``source``, ``source_key``, ``status``,
  ``stored_status``, ``status_shown``, ``approver``, ``granted_at``, ``review_by``, ``expires_at``, ``days_left``
  (whole days until ``expires_at``, negative once past, null with no expiry), ``findings_bound`` (open findings its
  instances point at), ``findings_covered`` (those the coverage rule says are covered at ``as_of``), ``instances``,
  ``instances_held``, ``instances_falsified``, ``instances_never_checked``, ``last_verified`` (the latest
  ``verified_at`` of its instances, null when none was ever checked).
- ``counts_kind``: one row per kind in the vocabulary, then ``not stated``: ``key``, ``label``, ``value``.
- ``counts_status``: one row per effective status: ``key``, ``label``, ``value``.
- ``counts_attention``: two rows, ``review-due`` (``review_by`` at or before ``as_of`` plus the window, on an
  exception whose effective status is ``active``; ``detail`` says how many of those are already overdue) and
  ``falsified`` (exceptions with at least one instance whose last check falsified it): ``key``, ``label``, ``value``,
  ``detail``.

``exception-profile`` inputs: ``exception_id``, ``view`` (default ``header``), ``as_of``, ``max_results``. An id that
is absent, is not an id, or names no live exception returns no rows, in every view: the page says so in a sentence.

- ``header``: one row, the register row's fields plus ``justification``, ``description``, ``verify_within_hours``.
- ``instances``: one row per instance the exception grants. ``entity_id``, ``name``, ``vulnerability`` and
  ``vulnerability_id`` (null unless it exempts exactly one), ``scope`` (the names of its live anchors),
  ``anchors`` and ``anchor_count`` (live anchors against the number declared), ``outcome`` (``held``, ``falsified``
  or ``never checked``), ``verified_at``, ``fresh`` (the check is within the exception's window at ``as_of``) and
  ``fresh_shown`` (``yes`` or ``no``), ``detail``.
- ``findings``: one row per finding an instance of the exception points at, open or not. ``entity_id``, ``name``,
  ``finding_status``, ``covered`` (true or false for an open finding, null for one that is not open), ``covered_shown``
  (``yes``, ``no`` or ``not judged``), ``reason`` (the coverage rule's, or ``finding is not open``), ``instance``.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from tap_grid.gryphon import read_scope
from tap_grid.models import Search

from ..models.compliance_exception import _KIND_VALUES, ComplianceException
from ..models.compliance_exception_instance import ComplianceExceptionInstance
from ..models.compliance_finding import ComplianceFinding
from ..models.compliance_vulnerability import ComplianceVulnerability
from .exception_coverage import (
    COVERS_EDGE,
    EXEMPTS_EDGE,
    GRANTS_EDGE,
    SCOPED_EDGE,
    _envelope,
    _fresh,
    _inputs,
    _pairs,
    best_verdict,
    coverage_verdicts,
)

REGISTER_VIEWS = ("rows", "counts_kind", "counts_status", "counts_attention")
PROFILE_VIEWS = ("header", "instances", "findings")
#: Effective statuses, in the order the status cards are drawn.
STATUSES = ("active", "not-granted", "expired", "revoked")
STATUS_LABELS = {"active": "Active", "not-granted": "Not yet granted", "expired": "Expired", "revoked": "Revoked"}
KIND_NOT_STATED = "not stated"
NEVER_CHECKED = "never checked"
DEFAULT_REVIEW_WINDOW_DAYS = 30


def effective_status(exception: ComplianceException, as_of: datetime) -> str:
    """The status the dates support at ``as_of`` (see the module docstring for the order)."""
    if exception.status == "revoked":
        return "revoked"
    if exception.status == "expired" or (exception.expires_at is not None and exception.expires_at <= as_of):
        return "expired"
    if exception.granted_at is None or exception.granted_at > as_of:
        return "not-granted"
    return "active"


REGISTER_INPUTS = frozenset({"view", "as_of", "review_window_days", "max_results"})
PROFILE_INPUTS = frozenset({"exception_id", "view", "as_of", "max_results"})


def _known(inputs: dict[str, Any], allowed: frozenset[str]) -> None:
    """Refuse an input the runner does not read, by name: a misspelt one must not pass as a default."""
    unknown = sorted(set(inputs) - allowed)
    if unknown:
        raise ValueError(f"unknown input {', '.join(unknown)}; this runner reads {', '.join(sorted(allowed))}")


def _listed(everything: list[dict[str, Any]], limit: int) -> dict[str, Any]:
    """The first ``limit`` rows, and a warning naming how many were left out: a cut list must never read as whole."""
    envelope = _envelope(everything[:limit])
    envelope["info"]["total_rows"] = len(everything)
    if len(everything) > limit:
        envelope["warnings"]["rows_omitted"] = [f"{len(everything) - limit} of {len(everything)} rows were left out; max_results is {limit}"]
    return envelope


def _view(inputs: dict[str, Any], allowed: tuple[str, ...]) -> str:
    view = inputs.get("view", allowed[0])
    if view not in allowed:
        raise ValueError(f"view must be one of {', '.join(allowed)}")
    return view


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value is not None else None


def _days_left(expires_at: datetime | None, as_of: datetime) -> int | None:
    """Whole days until the expiry: 0 on its last day, negative once it has passed."""
    if expires_at is None:
        return None
    return (expires_at - as_of) // timedelta(days=1)


def _instances_of(exception_ids: list[str], *, db_alias: str) -> dict[str, list[ComplianceExceptionInstance]]:
    """Each exception's live instances, in instance-id order."""
    grants = _pairs(
        GRANTS_EDGE,
        db_alias=db_alias,
        from_entity_id__in=exception_ids,
        to_entity__entity_type=ComplianceExceptionInstance.ENTITY_TYPE,
    )
    rows = {
        str(row.entity_id): row
        for row in read_scope.node_relation(
            read_scope.DEFAULT_SCOPE, ComplianceExceptionInstance, db_alias=db_alias
        ).filter(entity_id__in=sorted({instance for _exception, instance in grants}))
    }
    by_exception: dict[str, list[ComplianceExceptionInstance]] = defaultdict(list)
    for exception, instance in sorted(grants):
        if instance in rows:
            by_exception[exception].append(rows[instance])
    return by_exception


def _bound_findings(instance_ids: list[str], *, db_alias: str, open_only: bool) -> dict[str, set[str]]:
    """instance -> the findings it points at with a live COVERS edge."""
    filters: dict[str, Any] = {
        "from_entity_id__in": instance_ids,
        "to_entity__entity_type": ComplianceFinding.ENTITY_TYPE,
    }
    if open_only:
        filters[f"to_entity__{ComplianceFinding.__name__.lower()}__status"] = "open"
    bound: dict[str, set[str]] = defaultdict(set)
    for instance, finding in _pairs(COVERS_EDGE, db_alias=db_alias, **filters):
        bound[instance].add(finding)
    return bound


def _own(verdicts: list[dict[str, Any]], instance_ids: set[str]) -> list[dict[str, Any]]:
    """The rule's verdicts on one exception's own instances. Two exceptions can cover one finding, so whether THIS one
    does is read from its instances, never from the single row the coverage runner reports per finding."""
    return [verdict for verdict in verdicts if verdict["instance_id"] in instance_ids]


def _register_row(
    exception: ComplianceException,
    instances: list[ComplianceExceptionInstance],
    bound: dict[str, set[str]],
    coverage: dict[str, list[dict[str, Any]]],
    as_of: datetime,
) -> dict[str, Any]:
    exception_id = str(exception.entity_id)
    status = effective_status(exception, as_of)
    findings = {finding for instance in instances for finding in bound.get(str(instance.entity_id), set())}
    mine = {str(instance.entity_id) for instance in instances}
    covered = {f for f in findings if any(verdict["covered"] for verdict in _own(coverage.get(f, []), mine))}
    checked = [instance.verified_at for instance in instances if instance.verified_at is not None]
    return {
        "entity_id": exception_id,
        "kind": exception.kind,
        "name": exception.name,
        "source": exception.source,
        "source_key": exception.source_key,
        "status": status,
        "stored_status": exception.status,
        "status_shown": status if status == exception.status else f"{status} (stored {exception.status})",
        "approver": exception.approver,
        "granted_at": _iso(exception.granted_at),
        "review_by": _iso(exception.review_by),
        "expires_at": _iso(exception.expires_at),
        "days_left": _days_left(exception.expires_at, as_of),
        "findings_bound": len(findings),
        "findings_covered": len(covered),
        "instances": len(instances),
        "instances_held": sum(1 for i in instances if i.outcome == "held"),
        "instances_falsified": sum(1 for i in instances if i.outcome == "falsified"),
        "instances_never_checked": sum(1 for i in instances if i.outcome is None),
        "last_verified": _iso(max(checked)) if checked else None,
    }


def _register_rows(as_of: datetime, *, db_alias: str, only: str | None = None) -> list[dict[str, Any]]:
    relation = read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceException, db_alias=db_alias)
    exceptions = list(relation.filter(entity_id=only) if only is not None else relation)
    by_exception = _instances_of([str(e.entity_id) for e in exceptions], db_alias=db_alias)
    instance_ids = sorted({str(i.entity_id) for instances in by_exception.values() for i in instances})
    bound = _bound_findings(instance_ids, db_alias=db_alias, open_only=True)
    coverage = coverage_verdicts(as_of, db_alias=db_alias) if bound else {}
    rows = [_register_row(e, by_exception.get(str(e.entity_id), []), bound, coverage, as_of) for e in exceptions]
    rows.sort(key=lambda r: (r["name"], r["entity_id"]))
    return rows


def _review_window(inputs: dict[str, Any]) -> int:
    days = inputs.get("review_window_days", DEFAULT_REVIEW_WINDOW_DAYS)
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValueError("review_window_days must be an integer of 1 or more")
    return days


def exception_register(search: Search, inputs: dict[str, Any], *, db_alias: str, layer: str = "full") -> dict[str, Any]:
    """Every live exception as a row, or the register counted by kind, by effective status, or by what needs a look.

    req-compliance-core-exception-pages
    """
    _known(inputs, REGISTER_INPUTS)
    view = _view(inputs, REGISTER_VIEWS)
    window = _review_window(inputs)
    _, as_of, max_results = _inputs(inputs)
    rows = _register_rows(as_of, db_alias=db_alias)
    if view == "rows":
        return _listed(rows, max_results)
    if view == "counts_kind":
        counts = dict.fromkeys((*_KIND_VALUES, KIND_NOT_STATED), 0)
        for row in rows:
            counts[row["kind"] or KIND_NOT_STATED] += 1
        return _envelope([{"key": k, "label": k.replace("-", " ").capitalize(), "value": v} for k, v in counts.items()])
    if view == "counts_status":
        by_status = dict.fromkeys(STATUSES, 0)
        for row in rows:
            by_status[row["status"]] += 1
        return _envelope([{"key": s, "label": STATUS_LABELS[s], "value": v} for s, v in by_status.items()])
    horizon = as_of + timedelta(days=window)
    due = [r for r in rows if r["status"] == "active" and r["review_by"] is not None and datetime.fromisoformat(r["review_by"]) <= horizon]
    overdue = sum(1 for r in due if datetime.fromisoformat(r["review_by"]) < as_of)
    falsified = sum(1 for r in rows if r["instances_falsified"])
    return _envelope(
        [
            {
                "key": "review-due",
                "label": f"Review due in {window} days",
                "value": len(due),
                "detail": f"{overdue} already overdue" if overdue else "none overdue",
            },
            {
                "key": "falsified",
                "label": "Falsified",
                "value": falsified,
                "detail": "exceptions with an instance whose last check showed it false",
            },
        ]
    )


def _exception_id(inputs: dict[str, Any]) -> str:
    exception_id = inputs.get("exception_id")
    if exception_id is None or exception_id == "":
        # A page opened with no id is a state, not a fault: it names no exception.
        return ""
    if not isinstance(exception_id, str):
        raise ValueError("exception_id must be a string: the entity id of one exception")
    try:
        return str(UUID(exception_id))
    except ValueError:
        # Not an id at all names no exception, the same answer as an id that names none.
        return ""


def _names(entity_ids: set[str], *, db_alias: str) -> dict[str, str]:
    """Spine names of live nodes of any type: an anchor is whatever a producer's world offers."""
    rows = read_scope.refetch_nodes(read_scope.DEFAULT_SCOPE, entity_ids, db_alias=db_alias)
    return {str(row.pk): row.name for row in rows}


def _instance_rows(
    exception: ComplianceException, instances: list[ComplianceExceptionInstance], as_of: datetime, *, db_alias: str
) -> list[dict[str, Any]]:
    instance_ids = [str(i.entity_id) for i in instances]
    exempts: dict[str, set[str]] = defaultdict(set)
    for instance, vulnerability in _pairs(
        EXEMPTS_EDGE,
        db_alias=db_alias,
        from_entity_id__in=instance_ids,
        to_entity__entity_type=ComplianceVulnerability.ENTITY_TYPE,
    ):
        exempts[instance].add(vulnerability)
    anchors: dict[str, set[str]] = defaultdict(set)
    for instance, target in _pairs(SCOPED_EDGE, db_alias=db_alias, from_entity_id__in=instance_ids):
        anchors[instance].add(target)
    names = _names({t for ts in (*exempts.values(), *anchors.values()) for t in ts}, db_alias=db_alias)
    rows = []
    for instance in instances:
        instance_id = str(instance.entity_id)
        exempted = sorted(exempts.get(instance_id, set()))
        scope = sorted(names.get(target, target) for target in anchors.get(instance_id, set()))
        rows.append(
            {
                "entity_id": instance_id,
                "name": instance.name,
                "vulnerability": names.get(exempted[0]) if len(exempted) == 1 else None,
                "vulnerability_id": exempted[0] if len(exempted) == 1 else None,
                "scope": ", ".join(scope),
                "anchors": len(scope),
                "anchor_count": instance.anchor_count,
                "outcome": instance.outcome or NEVER_CHECKED,
                "verified_at": _iso(instance.verified_at),
                "fresh": (fresh := _fresh(instance, exception.verify_within_hours, as_of)),
                "fresh_shown": "yes" if fresh else "no",
                "detail": instance.detail,
            }
        )
    return rows


def _finding_rows(instances: list[ComplianceExceptionInstance], as_of: datetime, *, db_alias: str) -> list[dict[str, Any]]:
    by_id = {str(i.entity_id): i for i in instances}
    bound = _bound_findings(sorted(by_id), db_alias=db_alias, open_only=False)
    finding_ids = sorted({finding for findings in bound.values() for finding in findings})
    findings = {
        str(row.entity_id): row
        for row in read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceFinding, db_alias=db_alias).filter(
            entity_id__in=finding_ids
        )
    }
    coverage = coverage_verdicts(as_of, db_alias=db_alias) if finding_ids else {}
    rows = []
    for finding_id in finding_ids:
        finding = findings.get(finding_id)
        if finding is None:
            continue
        mine = sorted(i for i, bound_findings in bound.items() if finding_id in bound_findings)
        # This exception's own verdict: the best of ITS instances, whatever another exception's instance does.
        own = _own(coverage.get(finding_id, []), set(by_id))
        if finding.status != "open":
            covered, reason, instance = None, "finding is not open", by_id[mine[0]].name
        elif not own:
            # The rule gave no verdict for an open, bound finding (it changed between the two reads): say so, never guess.
            covered, reason, instance = False, "the coverage rule returned no verdict", by_id[mine[0]].name
        else:
            verdict = best_verdict(own)
            covered, reason, instance = verdict["covered"], verdict["reason"], by_id[verdict["instance_id"]].name
        rows.append(
            {
                "entity_id": finding_id,
                "name": finding.name,
                "finding_status": finding.status,
                "covered": covered,
                "covered_shown": {True: "yes", False: "no", None: "not judged"}[covered],
                "reason": reason,
                "instance": instance,
            }
        )
    rows.sort(key=lambda r: (r["name"], r["entity_id"]))
    return rows


def exception_profile(search: Search, inputs: dict[str, Any], *, db_alias: str, layer: str = "full") -> dict[str, Any]:
    """One exception: its fields, the instances it grants, or the findings those instances point at.

    req-compliance-core-exception-pages
    """
    _known(inputs, PROFILE_INPUTS)
    view = _view(inputs, PROFILE_VIEWS)
    exception_id = _exception_id(inputs)
    _, as_of, max_results = _inputs(inputs)
    exception = (
        read_scope.node_relation(read_scope.DEFAULT_SCOPE, ComplianceException, db_alias=db_alias)
        .filter(entity_id=exception_id)
        .first()
        if exception_id
        else None
    )
    if exception is None:
        return _envelope([])
    if view == "header":
        (row,) = _register_rows(as_of, db_alias=db_alias, only=exception_id)
        row.update(
            justification=exception.justification,
            description=exception.description,
            verify_within_hours=exception.verify_within_hours,
        )
        return _envelope([row])
    instances = _instances_of([exception_id], db_alias=db_alias).get(exception_id, [])
    if view == "instances":
        return _listed(_instance_rows(exception, instances, as_of, db_alias=db_alias), max_results)
    return _listed(_finding_rows(instances, as_of, db_alias=db_alias), max_results)

"""The finding's status (`req-compliance-core-finding-status`).

`status` is `open`, `resolved` or `withdrawn`. `withdrawn` is a finding that left the open set without a fix, kept
apart from `resolved` so that no consumer reports it as remediated (Issue# 136 - compliance-core-tap).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
import tap_plugin.compliance_core.models as compliance  # noqa: F401 - trigger model registration
from tap_plugin.compliance_core.models.compliance_finding import WITHDRAWAL_REASON_CONVENTION

from tap_grid.models import Entity
from tap_grid.registry import get_model_class
from tap_grid.services import create_node, replace_node

FINDING_TYPE = "compliance_core__compliance_finding"
FINDING = {"source": "qualys", "source_key": "acme|1001|CVE-2026-1", "name": "CVE-2026-1"}

pytestmark = pytest.mark.django_db


def _status(entity_id: Any) -> str:
    return get_model_class(FINDING_TYPE).objects.get(entity=Entity.objects.get(pk=entity_id)).status


class TestFindingStatus:
    @pytest.mark.spec("req-compliance-core-finding-status-1")
    @pytest.mark.parametrize("status", ["open", "resolved", "withdrawn"])
    def test_each_status_is_accepted(self, status: str) -> None:
        result = create_node(FINDING_TYPE, {**FINDING, "status": status})
        assert result.success, result.errors
        assert _status(result.entity_id) == status

    @pytest.mark.spec("req-compliance-core-finding-status-1")
    def test_a_finding_moves_between_the_statuses(self) -> None:
        created = create_node(FINDING_TYPE, {**FINDING, "status": "open"})
        assert created.success, created.errors
        for status in ("withdrawn", "open", "withdrawn", "resolved", "withdrawn"):
            done = replace_node(created.entity_id, {**FINDING, "status": status})
            assert done.success, done.errors
            assert _status(created.entity_id) == status

    @pytest.mark.spec("req-compliance-core-finding-status-2")
    @pytest.mark.parametrize("status", ["closed", "remediated", "Withdrawn", ""])
    def test_another_value_is_refused(self, status: str) -> None:
        result = create_node(FINDING_TYPE, {**FINDING, "status": status})
        assert not result.success


def _reason(entity_id: Any) -> str | None:
    return get_model_class(FINDING_TYPE).objects.get(entity=Entity.objects.get(pk=entity_id)).withdrawal_reason


class TestWithdrawalReason:
    @pytest.mark.spec("req-compliance-core-finding-status-4")
    @pytest.mark.parametrize("reason", [*WITHDRAWAL_REASON_CONVENTION, "retired by the producer's own rule", None])
    def test_a_conventional_or_producer_reason_is_kept(self, reason: str | None) -> None:
        result = create_node(FINDING_TYPE, {**FINDING, "status": "withdrawn", "withdrawal_reason": reason})
        assert result.success, result.errors
        assert _reason(result.entity_id) == reason

    @pytest.mark.spec("req-compliance-core-finding-status-4")
    @pytest.mark.parametrize("reason", ["", 3, ["not_returned"]])
    def test_an_empty_or_non_string_reason_is_refused(self, reason: Any) -> None:
        assert not create_node(FINDING_TYPE, {**FINDING, "status": "withdrawn", "withdrawal_reason": reason}).success

    @pytest.mark.spec("req-compliance-core-finding-status-5")
    def test_unwritten_is_null_and_null_clears_it(self) -> None:
        created = create_node(FINDING_TYPE, {**FINDING, "status": "open"})
        assert created.success, created.errors
        assert _reason(created.entity_id) is None
        assert replace_node(created.entity_id, {**FINDING, "status": "withdrawn", "withdrawal_reason": "target_not_returned"}).success
        assert _reason(created.entity_id) == "target_not_returned"
        assert replace_node(created.entity_id, {**FINDING, "status": "open", "withdrawal_reason": None}).success
        assert _reason(created.entity_id) is None


def _withdrawn_at(entity_id: Any) -> Any:
    return get_model_class(FINDING_TYPE).objects.get(entity=Entity.objects.get(pk=entity_id)).withdrawn_at


class TestWithdrawnAt:
    @pytest.mark.spec("req-compliance-core-finding-status-6")
    def test_a_date_time_is_kept(self) -> None:
        result = create_node(FINDING_TYPE, {**FINDING, "status": "withdrawn", "withdrawn_at": "2026-12-11T18:00:00+00:00"})
        assert result.success, result.errors
        assert _withdrawn_at(result.entity_id) == datetime(2026, 12, 11, 18, tzinfo=UTC)

    @pytest.mark.spec("req-compliance-core-finding-status-6")
    @pytest.mark.parametrize("value", ["2026-12-11", "yesterday", "", 3])
    def test_a_value_that_is_not_a_date_time_is_refused(self, value: Any) -> None:
        assert not create_node(FINDING_TYPE, {**FINDING, "status": "withdrawn", "withdrawn_at": value}).success

    @pytest.mark.spec("req-compliance-core-finding-status-6")
    def test_unwritten_is_null_and_null_clears_it(self) -> None:
        created = create_node(FINDING_TYPE, {**FINDING, "status": "open"})
        assert created.success, created.errors
        assert _withdrawn_at(created.entity_id) is None
        withdrawn = {**FINDING, "status": "withdrawn", "withdrawal_reason": "not_returned", "withdrawn_at": "2026-12-11T18:00:00Z"}
        assert replace_node(created.entity_id, withdrawn).success
        assert _withdrawn_at(created.entity_id) == datetime(2026, 12, 11, 18, tzinfo=UTC)
        assert replace_node(created.entity_id, {**FINDING, "status": "open", "withdrawal_reason": None, "withdrawn_at": None}).success
        assert _withdrawn_at(created.entity_id) is None

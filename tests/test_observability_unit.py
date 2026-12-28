"""Offline unit tests for observability helpers and recovery lab metadata."""

import pytest

from aftercare import observability, recovery_lab
from aftercare.contracts import BusinessError


def test_percentile_handles_empty_and_ordered_values():
    assert observability._percentile([], 95) == 0
    assert observability._percentile([10], 95) == 10
    values = [100, 20, 40, 80, 60]
    assert observability._percentile(values, 50) == 60
    assert observability._percentile(values, 95) == 100


def test_v2_review_summary_reads_verified_deepseek_artifacts():
    summary = observability._load_v2_review_summary()
    assert summary is not None
    assert summary["model"] == "DeepSeek-V3.2"
    assert summary["full"]["planned"] == 48
    assert summary["full"]["correct"] == 30
    assert summary["full"]["reply_passed"] == 31
    assert summary["baseline"]["planned"] == 48
    assert summary["baseline"]["correct"] == 14
    assert summary["baseline"]["reply_passed"] == 15


def test_recovery_lab_rejects_unknown_scenario():
    with pytest.raises(BusinessError, match="不支持的演练场景"):
        recovery_lab.run_scenario("does-not-exist")

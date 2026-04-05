"""Tests for daily operational checks module."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime
import pytest
from models import DailyCheck, CheckType, DiagnosticResult, SAMPLE_DAILY_CHECKS
from daily_checks import (
    get_failed_checks, get_checks_needing_follow_up, get_checks_by_venue,
    get_checks_by_type, resolve_check, compute_check_summary,
    build_recommended_actions, build_daily_check_report,
)


def make_check(check_type=CheckType.BACKUP_VERIFICATION,
               result=DiagnosticResult.PASS, venue="TestVenue",
               action_taken=None) -> DailyCheck:
    return DailyCheck(
        check_id="CHK-TEST", venue=venue, check_type=check_type,
        result=result, detail="test detail",
        checked_at=datetime.utcnow(), engineer="TestEng",
        action_taken=action_taken,
    )


class TestGetFailedChecks:
    def test_returns_failed(self):
        c = make_check(result=DiagnosticResult.FAIL)
        assert c in get_failed_checks([c])

    def test_excludes_pass(self):
        c = make_check(result=DiagnosticResult.PASS)
        assert c not in get_failed_checks([c])

    def test_excludes_warning(self):
        c = make_check(result=DiagnosticResult.WARNING)
        assert c not in get_failed_checks([c])


class TestGetChecksNeedingFollowUp:
    def test_failed_without_action(self):
        c = make_check(result=DiagnosticResult.FAIL)
        assert c in get_checks_needing_follow_up([c])

    def test_failed_with_action_excluded(self):
        c = make_check(result=DiagnosticResult.FAIL, action_taken="Fixed it")
        assert c not in get_checks_needing_follow_up([c])

    def test_pass_excluded(self):
        c = make_check(result=DiagnosticResult.PASS)
        assert c not in get_checks_needing_follow_up([c])


class TestGetChecksByVenue:
    def test_filters_by_venue(self):
        c1 = make_check(venue="Mayfair")
        c2 = make_check(venue="Soho")
        result = get_checks_by_venue([c1, c2], "Mayfair")
        assert c1 in result
        assert c2 not in result

    def test_case_insensitive(self):
        c = make_check(venue="Mayfair")
        assert c in get_checks_by_venue([c], "mayfair")


class TestGetChecksByType:
    def test_filters_by_type(self):
        c1 = make_check(CheckType.BACKUP_VERIFICATION)
        c2 = make_check(CheckType.SECURITY_SCAN)
        result = get_checks_by_type([c1, c2], CheckType.BACKUP_VERIFICATION)
        assert c1 in result
        assert c2 not in result


class TestResolveCheck:
    def test_sets_action_taken(self):
        c = make_check(result=DiagnosticResult.FAIL)
        result = resolve_check(c, "Restarted backup service")
        assert result.action_taken == "Restarted backup service"

    def test_needs_follow_up_false_after_resolve(self):
        c = make_check(result=DiagnosticResult.FAIL)
        resolved = resolve_check(c, "Fixed")
        assert resolved.needs_follow_up is False


class TestComputeCheckSummary:
    def test_counts_passed(self):
        checks = [make_check(result=DiagnosticResult.PASS) for _ in range(3)]
        summary = compute_check_summary(checks)
        assert summary["passed"] == 3

    def test_counts_failed(self):
        checks = [make_check(result=DiagnosticResult.FAIL) for _ in range(2)]
        summary = compute_check_summary(checks)
        assert summary["failed"] == 2

    def test_counts_warnings(self):
        checks = [make_check(result=DiagnosticResult.WARNING) for _ in range(1)]
        summary = compute_check_summary(checks)
        assert summary["warnings"] == 1

    def test_pending_actions_count(self):
        c_no_action = make_check(result=DiagnosticResult.FAIL)
        c_actioned = make_check(result=DiagnosticResult.FAIL, action_taken="Done")
        summary = compute_check_summary([c_no_action, c_actioned])
        assert summary["pending_actions"] == 1

    def test_health_score_100_all_pass(self):
        checks = [make_check(result=DiagnosticResult.PASS) for _ in range(3)]
        summary = compute_check_summary(checks)
        assert summary["health_score"] == 100

    def test_health_score_decreases_with_failures(self):
        c_fail = make_check(result=DiagnosticResult.FAIL)
        c_pass = make_check(result=DiagnosticResult.PASS)
        s1 = compute_check_summary([c_fail])
        s2 = compute_check_summary([c_pass])
        assert s1["health_score"] < s2["health_score"]

    def test_health_score_not_negative(self):
        checks = [make_check(result=DiagnosticResult.FAIL) for _ in range(10)]
        summary = compute_check_summary(checks)
        assert summary["health_score"] >= 0

    def test_by_venue_populated(self):
        c = make_check(venue="Mayfair")
        summary = compute_check_summary([c])
        assert "Mayfair" in summary["by_venue"]


class TestBuildRecommendedActions:
    def test_backup_failure_urgent(self):
        c = make_check(CheckType.BACKUP_VERIFICATION, DiagnosticResult.FAIL)
        actions = build_recommended_actions([c])
        assert any("URGENT" in a or "backup" in a.lower() for a in actions)

    def test_security_failure_high(self):
        c = make_check(CheckType.SECURITY_SCAN, DiagnosticResult.FAIL)
        actions = build_recommended_actions([c])
        assert any("HIGH" in a or "security" in a.lower() or "AV" in a for a in actions)

    def test_patch_failure_medium(self):
        c = make_check(CheckType.PATCH_STATUS, DiagnosticResult.FAIL)
        actions = build_recommended_actions([c])
        assert any("MEDIUM" in a or "patch" in a.lower() for a in actions)

    def test_pass_no_action(self):
        c = make_check(result=DiagnosticResult.PASS)
        actions = build_recommended_actions([c])
        assert len(actions) == 0

    def test_actioned_check_no_new_action(self):
        c = make_check(result=DiagnosticResult.FAIL, action_taken="Done")
        actions = build_recommended_actions([c])
        assert len(actions) == 0

    def test_warning_generates_monitor_action(self):
        c = make_check(result=DiagnosticResult.WARNING)
        actions = build_recommended_actions([c])
        assert any("MONITOR" in a for a in actions)


class TestBuildDailyCheckReport:
    def test_returns_string(self):
        report = build_daily_check_report(SAMPLE_DAILY_CHECKS)
        assert isinstance(report, str)

    def test_report_contains_header(self):
        report = build_daily_check_report(SAMPLE_DAILY_CHECKS)
        assert "DAILY" in report.upper()

    def test_report_contains_venue(self):
        report = build_daily_check_report(SAMPLE_DAILY_CHECKS)
        assert "Mayfair" in report

    def test_report_empty_input(self):
        report = build_daily_check_report([])
        assert isinstance(report, str)


class TestSampleDailyChecks:
    def test_sample_checks_count(self):
        assert len(SAMPLE_DAILY_CHECKS) == 5

    def test_has_pass_checks(self):
        passes = [c for c in SAMPLE_DAILY_CHECKS if c.result == DiagnosticResult.PASS]
        assert len(passes) >= 1

    def test_has_fail_checks(self):
        fails = get_failed_checks(SAMPLE_DAILY_CHECKS)
        assert len(fails) >= 1

    def test_has_warning_checks(self):
        warnings = [c for c in SAMPLE_DAILY_CHECKS if c.result == DiagnosticResult.WARNING]
        assert len(warnings) >= 1

    def test_venue_distribution(self):
        venues = {c.venue for c in SAMPLE_DAILY_CHECKS}
        assert len(venues) >= 2

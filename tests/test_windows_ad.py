"""Tests for Windows Desktop and Active Directory troubleshooting engine."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime
import pytest
from models import (
    ADDiagnostic, ADIssueType, DiagnosticResult,
    SAMPLE_AD_DIAGNOSTICS,
)
from windows_ad_troubleshoot import (
    diagnose_windows_desktop, diagnose_ad_issue, diagnose_all_ad_issues,
    get_critical_ad_issues, compute_ad_health_summary, build_ad_investigation_report,
    ISSUE_REMEDIATIONS,
)


def make_ad_diagnostic(issue_type=ADIssueType.ACCOUNT_LOCKED_OUT,
                        result=DiagnosticResult.FAIL) -> ADDiagnostic:
    return ADDiagnostic(
        username="test.user", venue="TestVenue",
        issue_type=issue_type, result=result,
        detail="test detail", checked_at=datetime.utcnow(),
    )


class TestDiagnoseWindowsDesktop:
    def test_returns_list(self):
        results = diagnose_windows_desktop("PC-01", "Mayfair", "Windows 11", ["slow"])
        assert isinstance(results, list)
        assert len(results) > 0

    def test_slow_symptom_detected(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["slow performance"])
        assert any("CPU" in r.check_name or "pressure" in r.check_name for r in results)

    def test_bsod_symptom_detected(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["bsod crash"])
        assert any("crash" in r.check_name.lower() for r in results)

    def test_network_symptom_detected(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["no network"])
        assert any("network" in r.check_name.lower() for r in results)

    def test_printer_symptom_detected(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["printer offline"])
        assert any("print" in r.check_name.lower() for r in results)

    def test_update_symptom_detected(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["missing update"])
        assert any("update" in r.check_name.lower() or "patch" in r.check_name.lower()
                   for r in results)

    def test_unknown_symptom_fallback(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["something random"])
        assert len(results) == 1
        assert results[0].result == DiagnosticResult.UNKNOWN

    def test_device_name_in_result(self):
        results = diagnose_windows_desktop("MY-DEVICE", "V", "Win 11", ["slow"])
        assert all(r.device_name == "MY-DEVICE" for r in results)

    def test_venue_in_result(self):
        results = diagnose_windows_desktop("PC", "Soho", "Win 11", ["slow"])
        assert all(r.venue == "Soho" for r in results)

    def test_remediation_not_none(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11", ["slow"])
        assert all(r.remediation is not None for r in results)

    def test_multiple_symptoms(self):
        results = diagnose_windows_desktop("PC-01", "V", "Win 11",
                                           ["slow performance", "no network"])
        assert len(results) >= 2


class TestDiagnoseAdIssue:
    def test_adds_remediation(self):
        d = make_ad_diagnostic(ADIssueType.ACCOUNT_LOCKED_OUT)
        result = diagnose_ad_issue(d)
        assert result.remediation is not None
        assert len(result.remediation) > 20

    def test_does_not_overwrite_existing_remediation(self):
        d = make_ad_diagnostic()
        d.remediation = "custom fix"
        result = diagnose_ad_issue(d)
        assert result.remediation == "custom fix"

    def test_all_issue_types_have_remediation(self):
        for issue_type in ADIssueType:
            d = make_ad_diagnostic(issue_type)
            result = diagnose_ad_issue(d)
            assert result.remediation is not None


class TestDiagnoseAllAdIssues:
    def test_enriches_all(self):
        diags = [make_ad_diagnostic() for _ in range(3)]
        results = diagnose_all_ad_issues(diags)
        assert len(results) == 3
        assert all(r.remediation is not None for r in results)


class TestGetCriticalAdIssues:
    def test_locked_out_is_critical(self):
        d = make_ad_diagnostic(ADIssueType.ACCOUNT_LOCKED_OUT, DiagnosticResult.FAIL)
        assert d in get_critical_ad_issues([d])

    def test_profile_corruption_is_critical(self):
        d = make_ad_diagnostic(ADIssueType.PROFILE_CORRUPTION, DiagnosticResult.FAIL)
        assert d in get_critical_ad_issues([d])

    def test_warning_not_critical(self):
        d = make_ad_diagnostic(ADIssueType.ACCOUNT_LOCKED_OUT, DiagnosticResult.WARNING)
        assert d not in get_critical_ad_issues([d])

    def test_mailbox_full_not_critical(self):
        d = make_ad_diagnostic(ADIssueType.EXCHANGE_MAILBOX_FULL, DiagnosticResult.FAIL)
        assert d not in get_critical_ad_issues([d])


class TestComputeAdHealthSummary:
    def test_counts_failing(self):
        diags = [make_ad_diagnostic(result=DiagnosticResult.FAIL) for _ in range(3)]
        summary = compute_ad_health_summary(diags)
        assert summary["failing"] == 3

    def test_counts_warning(self):
        d = make_ad_diagnostic(result=DiagnosticResult.WARNING)
        summary = compute_ad_health_summary([d])
        assert summary["warning"] == 1

    def test_health_score_below_100_for_failures(self):
        d = make_ad_diagnostic(result=DiagnosticResult.FAIL)
        summary = compute_ad_health_summary([d])
        assert summary["health_score"] < 100

    def test_health_score_not_negative(self):
        diags = [make_ad_diagnostic(result=DiagnosticResult.FAIL) for _ in range(10)]
        summary = compute_ad_health_summary(diags)
        assert summary["health_score"] >= 0

    def test_by_issue_type_populated(self):
        d = make_ad_diagnostic(ADIssueType.PASSWORD_EXPIRED)
        summary = compute_ad_health_summary([d])
        assert "password_expired" in summary["by_issue_type"]


class TestBuildAdInvestigationReport:
    def test_returns_string(self):
        report = build_ad_investigation_report(SAMPLE_AD_DIAGNOSTICS)
        assert isinstance(report, str)

    def test_report_contains_header(self):
        report = build_ad_investigation_report(SAMPLE_AD_DIAGNOSTICS)
        assert "ACTIVE DIRECTORY" in report.upper()

    def test_report_contains_venue(self):
        report = build_ad_investigation_report(SAMPLE_AD_DIAGNOSTICS)
        assert "Mayfair" in report or "Covent Garden" in report

    def test_sample_data_report(self):
        report = build_ad_investigation_report(SAMPLE_AD_DIAGNOSTICS)
        assert "sarah.jenkins" in report or "CRITICAL" in report


class TestIssueRemediations:
    def test_all_issue_types_covered(self):
        for issue_type in ADIssueType:
            assert issue_type in ISSUE_REMEDIATIONS

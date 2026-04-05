"""Tests for network diagnostics engine."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime
import pytest
from models import NetworkFault, NetworkFaultType, SAMPLE_NETWORK_FAULTS
from network_diagnostics import (
    get_site_impacting_faults, get_faults_by_venue, get_faults_by_type,
    diagnose_fault, diagnose_all_faults, compute_network_health_summary,
    build_network_investigation_report, FAULT_REMEDIATIONS,
)


def make_fault(fault_type=NetworkFaultType.VOIP_CALL_QUALITY,
               resolved=False, venue="TestVenue") -> NetworkFault:
    return NetworkFault(
        fault_id="NF-TEST", venue=venue, fault_type=fault_type,
        affected="test devices", detail="test detail",
        detected_at=datetime.utcnow(), resolved=resolved,
    )


class TestGetSiteImpactingFaults:
    def test_dns_is_site_impacting(self):
        f = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        assert f in get_site_impacting_faults([f])

    def test_dhcp_is_site_impacting(self):
        f = make_fault(NetworkFaultType.DHCP_LEASE_EXPIRED)
        assert f in get_site_impacting_faults([f])

    def test_internet_is_site_impacting(self):
        f = make_fault(NetworkFaultType.INTERNET_CONNECTIVITY)
        assert f in get_site_impacting_faults([f])

    def test_voip_not_site_impacting(self):
        f = make_fault(NetworkFaultType.VOIP_CALL_QUALITY)
        assert f not in get_site_impacting_faults([f])

    def test_firewall_not_site_impacting(self):
        f = make_fault(NetworkFaultType.FIREWALL_BLOCK)
        assert f not in get_site_impacting_faults([f])

    def test_resolved_excluded(self):
        f = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE, resolved=True)
        assert f not in get_site_impacting_faults([f])


class TestGetFaultsByVenue:
    def test_filters_by_venue(self):
        f1 = make_fault(venue="Mayfair")
        f2 = make_fault(venue="Soho")
        result = get_faults_by_venue([f1, f2], "Mayfair")
        assert f1 in result
        assert f2 not in result

    def test_case_insensitive(self):
        f = make_fault(venue="Mayfair")
        assert f in get_faults_by_venue([f], "mayfair")


class TestGetFaultsByType:
    def test_filters_by_type(self):
        f1 = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        f2 = make_fault(NetworkFaultType.VOIP_CALL_QUALITY)
        result = get_faults_by_type([f1, f2], NetworkFaultType.DNS_RESOLUTION_FAILURE)
        assert f1 in result
        assert f2 not in result


class TestDiagnoseFault:
    def test_adds_remediation(self):
        f = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        result = diagnose_fault(f)
        assert result.remediation is not None
        assert len(result.remediation) > 20

    def test_does_not_overwrite_existing(self):
        f = make_fault()
        f.remediation = "custom fix"
        result = diagnose_fault(f)
        assert result.remediation == "custom fix"

    def test_all_fault_types_have_remediation(self):
        for fault_type in NetworkFaultType:
            f = make_fault(fault_type)
            result = diagnose_fault(f)
            assert result.remediation is not None


class TestDiagnoseAllFaults:
    def test_enriches_all(self):
        faults = [make_fault() for _ in range(3)]
        results = diagnose_all_faults(faults)
        assert len(results) == 3
        assert all(r.remediation is not None for r in results)


class TestComputeNetworkHealthSummary:
    def test_counts_unresolved(self):
        faults = [make_fault(resolved=False) for _ in range(3)]
        summary = compute_network_health_summary(faults)
        assert summary["unresolved"] == 3

    def test_counts_resolved(self):
        f1 = make_fault(resolved=False)
        f2 = make_fault(resolved=True)
        summary = compute_network_health_summary([f1, f2])
        assert summary["resolved"] == 1

    def test_site_impacting_count(self):
        f = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        summary = compute_network_health_summary([f])
        assert summary["site_impacting"] == 1

    def test_health_score_decreases_with_site_impacting(self):
        f_site = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        f_minor = make_fault(NetworkFaultType.VOIP_CALL_QUALITY)
        s1 = compute_network_health_summary([f_site])
        s2 = compute_network_health_summary([f_minor])
        assert s1["health_score"] < s2["health_score"]

    def test_health_score_not_negative(self):
        faults = [make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE) for _ in range(10)]
        summary = compute_network_health_summary(faults)
        assert summary["health_score"] >= 0

    def test_by_venue_populated(self):
        f = make_fault(venue="Mayfair")
        summary = compute_network_health_summary([f])
        assert "Mayfair" in summary["by_venue"]

    def test_by_type_populated(self):
        f = make_fault(NetworkFaultType.VOIP_CALL_QUALITY)
        summary = compute_network_health_summary([f])
        assert "voip_call_quality" in summary["by_type"]


class TestBuildNetworkReport:
    def test_returns_string(self):
        report = build_network_investigation_report(SAMPLE_NETWORK_FAULTS)
        assert isinstance(report, str)

    def test_report_contains_header(self):
        report = build_network_investigation_report(SAMPLE_NETWORK_FAULTS)
        assert "NETWORK" in report.upper()

    def test_report_with_empty(self):
        report = build_network_investigation_report([])
        assert isinstance(report, str)

    def test_report_mentions_site_impacting(self):
        f = make_fault(NetworkFaultType.DNS_RESOLUTION_FAILURE)
        report = build_network_investigation_report([f])
        assert "SITE-IMPACTING" in report.upper() or "priority" in report.lower()


class TestFaultRemediations:
    def test_all_fault_types_covered(self):
        for fault_type in NetworkFaultType:
            assert fault_type in FAULT_REMEDIATIONS

    def test_dns_remediation_mentions_dns(self):
        rem = FAULT_REMEDIATIONS[NetworkFaultType.DNS_RESOLUTION_FAILURE]
        assert "DNS" in rem.upper() or "dns" in rem.lower()

    def test_voip_remediation_mentions_dscp(self):
        rem = FAULT_REMEDIATIONS[NetworkFaultType.VOIP_CALL_QUALITY]
        assert "DSCP" in rem or "QoS" in rem or "jitter" in rem.lower()

    def test_sonicwall_in_firewall_remediation(self):
        rem = FAULT_REMEDIATIONS[NetworkFaultType.FIREWALL_BLOCK]
        assert "Sonicwall" in rem or "sonicwall" in rem.lower()

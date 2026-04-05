"""Tests for core data models."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime, timedelta
import pytest
from models import (
    SupportTicket, TicketPriority, TicketStatus, TicketCategory,
    ADDiagnostic, ADIssueType, DiagnosticResult,
    NetworkFault, NetworkFaultType,
    EquipmentDeployment, EquipmentType,
    DailyCheck, CheckType,
    SAMPLE_TICKETS, SAMPLE_AD_DIAGNOSTICS, SAMPLE_NETWORK_FAULTS,
    SAMPLE_DEPLOYMENTS, SAMPLE_DAILY_CHECKS,
)


def make_ticket(priority=TicketPriority.P3_MEDIUM, hours_ago=2,
                status=TicketStatus.OPEN) -> SupportTicket:
    return SupportTicket(
        ticket_id="T-TEST",
        title="Test ticket",
        description="desc",
        venue="TestVenue",
        category=TicketCategory.WINDOWS_DESKTOP,
        priority=priority,
        status=status,
        created_at=datetime.utcnow() - timedelta(hours=hours_ago),
    )


class TestSupportTicket:
    def test_age_hours_open(self):
        t = make_ticket(hours_ago=3)
        assert t.age_hours >= 3

    def test_sla_p1_target(self):
        t = make_ticket(priority=TicketPriority.P1_CRITICAL)
        assert t.sla_target_hours == 1

    def test_sla_p2_target(self):
        t = make_ticket(priority=TicketPriority.P2_HIGH)
        assert t.sla_target_hours == 4

    def test_sla_p3_target(self):
        t = make_ticket(priority=TicketPriority.P3_MEDIUM)
        assert t.sla_target_hours == 8

    def test_sla_p4_target(self):
        t = make_ticket(priority=TicketPriority.P4_LOW)
        assert t.sla_target_hours == 24

    def test_within_sla_true(self):
        t = make_ticket(priority=TicketPriority.P3_MEDIUM, hours_ago=1)
        assert t.within_sla is True

    def test_within_sla_false(self):
        t = make_ticket(priority=TicketPriority.P1_CRITICAL, hours_ago=2)
        assert t.within_sla is False

    def test_is_open_open_status(self):
        t = make_ticket(status=TicketStatus.OPEN)
        assert t.is_open is True

    def test_is_open_in_progress(self):
        t = make_ticket(status=TicketStatus.IN_PROGRESS)
        assert t.is_open is True

    def test_is_open_escalated(self):
        t = make_ticket(status=TicketStatus.ESCALATED)
        assert t.is_open is True

    def test_is_open_resolved(self):
        t = make_ticket(status=TicketStatus.RESOLVED)
        assert t.is_open is False

    def test_is_open_closed(self):
        t = make_ticket(status=TicketStatus.CLOSED)
        assert t.is_open is False

    def test_needs_escalation_p1_old(self):
        t = make_ticket(priority=TicketPriority.P1_CRITICAL, hours_ago=1)
        t.status = TicketStatus.OPEN
        assert t.needs_escalation is True

    def test_needs_escalation_p2_not_escalated(self):
        t = make_ticket(priority=TicketPriority.P2_HIGH, hours_ago=1)
        assert t.needs_escalation is False

    def test_needs_escalation_p1_in_progress(self):
        t = make_ticket(priority=TicketPriority.P1_CRITICAL, hours_ago=1)
        t.status = TicketStatus.IN_PROGRESS
        assert t.needs_escalation is False

    def test_notes_default_empty(self):
        t = make_ticket()
        assert t.notes == []


class TestEquipmentDeployment:
    def test_laptop_complete(self):
        d = EquipmentDeployment(
            deployment_id="D1", venue="V", equipment_type=EquipmentType.LAPTOP,
            asset_tag="LT-01", assigned_user=None,
            imaging_complete=True, ad_joined=True, configured=True,
        )
        assert d.is_complete is True

    def test_laptop_incomplete_no_ad(self):
        d = EquipmentDeployment(
            deployment_id="D2", venue="V", equipment_type=EquipmentType.LAPTOP,
            asset_tag="LT-02", assigned_user=None,
            imaging_complete=True, ad_joined=False, configured=True,
        )
        assert d.is_complete is False

    def test_printer_complete_no_ad(self):
        d = EquipmentDeployment(
            deployment_id="D3", venue="V", equipment_type=EquipmentType.PRINTER,
            asset_tag="PR-01", assigned_user=None,
            imaging_complete=True, ad_joined=False, configured=True,
        )
        assert d.is_complete is True

    def test_pending_steps_laptop(self):
        d = EquipmentDeployment(
            deployment_id="D4", venue="V", equipment_type=EquipmentType.LAPTOP,
            asset_tag="LT-03", assigned_user=None,
            imaging_complete=True, ad_joined=False, configured=False,
        )
        steps = d.pending_steps
        assert "ad_join" in steps
        assert "configuration" in steps
        assert "imaging" not in steps

    def test_pending_steps_empty_when_complete(self):
        d = EquipmentDeployment(
            deployment_id="D5", venue="V", equipment_type=EquipmentType.LAPTOP,
            asset_tag="LT-04", assigned_user=None,
            imaging_complete=True, ad_joined=True, configured=True,
        )
        assert d.pending_steps == []


class TestDailyCheck:
    def test_needs_follow_up_true(self):
        c = DailyCheck(
            check_id="C1", venue="V", check_type=CheckType.BACKUP_VERIFICATION,
            result=DiagnosticResult.FAIL, detail="failed",
            checked_at=datetime.utcnow(), engineer="eng",
        )
        assert c.needs_follow_up is True

    def test_needs_follow_up_false_when_actioned(self):
        c = DailyCheck(
            check_id="C2", venue="V", check_type=CheckType.BACKUP_VERIFICATION,
            result=DiagnosticResult.FAIL, detail="failed",
            checked_at=datetime.utcnow(), engineer="eng",
            action_taken="Restarted backup job",
        )
        assert c.needs_follow_up is False

    def test_needs_follow_up_false_when_pass(self):
        c = DailyCheck(
            check_id="C3", venue="V", check_type=CheckType.BACKUP_VERIFICATION,
            result=DiagnosticResult.PASS, detail="ok",
            checked_at=datetime.utcnow(), engineer="eng",
        )
        assert c.needs_follow_up is False


class TestADDiagnostic:
    def test_is_critical_locked_out(self):
        d = ADDiagnostic(
            username="u", venue="V", issue_type=ADIssueType.ACCOUNT_LOCKED_OUT,
            result=DiagnosticResult.FAIL, detail="locked",
            checked_at=datetime.utcnow(),
        )
        assert d.is_critical is True

    def test_is_critical_profile_corruption(self):
        d = ADDiagnostic(
            username="u", venue="V", issue_type=ADIssueType.PROFILE_CORRUPTION,
            result=DiagnosticResult.FAIL, detail="corrupt",
            checked_at=datetime.utcnow(),
        )
        assert d.is_critical is True

    def test_is_critical_false_for_warning(self):
        d = ADDiagnostic(
            username="u", venue="V", issue_type=ADIssueType.EXCHANGE_MAILBOX_FULL,
            result=DiagnosticResult.WARNING, detail="full",
            checked_at=datetime.utcnow(),
        )
        assert d.is_critical is False


class TestNetworkFault:
    def test_site_impacting_dns(self):
        f = NetworkFault(
            fault_id="F1", venue="V", fault_type=NetworkFaultType.DNS_RESOLUTION_FAILURE,
            affected="all", detail="dns down", detected_at=datetime.utcnow(),
        )
        assert f.is_site_impacting is True

    def test_site_impacting_dhcp(self):
        f = NetworkFault(
            fault_id="F2", venue="V", fault_type=NetworkFaultType.DHCP_LEASE_EXPIRED,
            affected="all", detail="dhcp", detected_at=datetime.utcnow(),
        )
        assert f.is_site_impacting is True

    def test_not_site_impacting_voip(self):
        f = NetworkFault(
            fault_id="F3", venue="V", fault_type=NetworkFaultType.VOIP_CALL_QUALITY,
            affected="phones", detail="jitter", detected_at=datetime.utcnow(),
        )
        assert f.is_site_impacting is False


class TestSampleData:
    def test_sample_tickets_count(self):
        assert len(SAMPLE_TICKETS) == 8

    def test_sample_ad_diagnostics_count(self):
        assert len(SAMPLE_AD_DIAGNOSTICS) == 4

    def test_sample_network_faults_count(self):
        assert len(SAMPLE_NETWORK_FAULTS) == 4

    def test_sample_deployments_count(self):
        assert len(SAMPLE_DEPLOYMENTS) == 3

    def test_sample_daily_checks_count(self):
        assert len(SAMPLE_DAILY_CHECKS) == 5

    def test_sample_tickets_have_venues(self):
        assert all(t.venue for t in SAMPLE_TICKETS)

    def test_sample_tickets_p1_exists(self):
        p1 = [t for t in SAMPLE_TICKETS if t.priority == TicketPriority.P1_CRITICAL]
        assert len(p1) >= 1

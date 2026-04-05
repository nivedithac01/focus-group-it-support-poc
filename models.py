"""
Data models for the Focus Group IT Support Simulator.

Covers the core entities managed by an Onsite IT Technical Support Engineer
serving hospitality venues: support tickets, Windows/AD diagnostics, network
faults, equipment deployments, and daily operational checks.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class TicketPriority(Enum):
    P1_CRITICAL = 1   # site down / production blocked
    P2_HIGH     = 2   # significant user impact
    P3_MEDIUM   = 3   # degraded service
    P4_LOW      = 4   # minor / cosmetic


class TicketStatus(Enum):
    OPEN        = "open"
    IN_PROGRESS = "in_progress"
    ESCALATED   = "escalated"
    RESOLVED    = "resolved"
    CLOSED      = "closed"


class TicketCategory(Enum):
    WINDOWS_DESKTOP  = "windows_desktop"
    ACTIVE_DIRECTORY = "active_directory"
    OFFICE_365       = "office_365"
    NETWORKING       = "networking"
    PRINTER          = "printer"
    HARDWARE         = "hardware"
    VOIP             = "voip"
    SECURITY         = "security"
    OTHER            = "other"


class DiagnosticResult(Enum):
    PASS    = "pass"
    FAIL    = "fail"
    WARNING = "warning"
    UNKNOWN = "unknown"


class NetworkFaultType(Enum):
    DNS_RESOLUTION_FAILURE   = "dns_resolution_failure"
    DHCP_LEASE_EXPIRED       = "dhcp_lease_expired"
    SWITCH_PORT_DOWN         = "switch_port_down"
    WIRELESS_AUTH_FAILURE    = "wireless_auth_failure"
    VOIP_CALL_QUALITY        = "voip_call_quality"
    FIREWALL_BLOCK           = "firewall_block"
    INTERNET_CONNECTIVITY    = "internet_connectivity"


class ADIssueType(Enum):
    ACCOUNT_LOCKED_OUT       = "account_locked_out"
    PASSWORD_EXPIRED         = "password_expired"
    GROUP_POLICY_NOT_APPLIED = "group_policy_not_applied"
    PROFILE_CORRUPTION       = "profile_corruption"
    EXCHANGE_MAILBOX_FULL    = "exchange_mailbox_full"
    MFA_SETUP_FAILURE        = "mfa_setup_failure"
    LICENSE_NOT_ASSIGNED     = "license_not_assigned"


class EquipmentType(Enum):
    DESKTOP   = "desktop"
    LAPTOP    = "laptop"
    PRINTER   = "printer"
    MONITOR   = "monitor"
    PHONE     = "voip_phone"
    SWITCH    = "network_switch"
    AP        = "access_point"


class CheckType(Enum):
    BACKUP_VERIFICATION  = "backup_verification"
    SECURITY_SCAN        = "security_scan"
    DISK_HEALTH          = "disk_health"
    NETWORK_CONNECTIVITY = "network_connectivity"
    AD_REPLICATION       = "ad_replication"
    PATCH_STATUS         = "patch_status"


# ---------------------------------------------------------------------------
# Core data models
# ---------------------------------------------------------------------------

@dataclass
class SupportTicket:
    ticket_id:   str
    title:       str
    description: str
    venue:       str
    category:    TicketCategory
    priority:    TicketPriority
    status:      TicketStatus
    created_at:  datetime
    assigned_to: Optional[str] = None
    resolved_at: Optional[datetime] = None
    notes:       List[str] = field(default_factory=list)

    # SLA targets in hours per priority
    SLA_HOURS = {
        TicketPriority.P1_CRITICAL: 1,
        TicketPriority.P2_HIGH:     4,
        TicketPriority.P3_MEDIUM:   8,
        TicketPriority.P4_LOW:      24,
    }

    @property
    def age_hours(self) -> float:
        end = self.resolved_at or datetime.utcnow()
        return (end - self.created_at).total_seconds() / 3600

    @property
    def sla_target_hours(self) -> int:
        return self.SLA_HOURS[self.priority]

    @property
    def within_sla(self) -> bool:
        return self.age_hours <= self.sla_target_hours

    @property
    def is_open(self) -> bool:
        return self.status in (TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.ESCALATED)

    @property
    def needs_escalation(self) -> bool:
        return (
            self.priority == TicketPriority.P1_CRITICAL
            and self.status == TicketStatus.OPEN
            and self.age_hours > 0.5
        )


@dataclass
class WindowsDiagnostic:
    """Result of a Windows Desktop troubleshooting check."""
    device_name:   str
    venue:         str
    os_version:    str       # e.g. "Windows 10 Pro 22H2"
    check_name:    str
    result:        DiagnosticResult
    detail:        str
    checked_at:    datetime
    remediation:   Optional[str] = None

    @property
    def requires_action(self) -> bool:
        return self.result in (DiagnosticResult.FAIL, DiagnosticResult.WARNING)


@dataclass
class ADDiagnostic:
    """Result of an Active Directory / Office 365 check."""
    username:    str
    venue:       str
    issue_type:  ADIssueType
    result:      DiagnosticResult
    detail:      str
    checked_at:  datetime
    remediation: Optional[str] = None

    @property
    def is_critical(self) -> bool:
        return self.issue_type in (
            ADIssueType.ACCOUNT_LOCKED_OUT,
            ADIssueType.PROFILE_CORRUPTION,
        )


@dataclass
class NetworkFault:
    """A detected network fault at a venue."""
    fault_id:    str
    venue:       str
    fault_type:  NetworkFaultType
    affected:    str   # device/SSID/port description
    detail:      str
    detected_at: datetime
    resolved:    bool = False
    remediation: Optional[str] = None

    @property
    def is_site_impacting(self) -> bool:
        return self.fault_type in (
            NetworkFaultType.INTERNET_CONNECTIVITY,
            NetworkFaultType.DNS_RESOLUTION_FAILURE,
            NetworkFaultType.DHCP_LEASE_EXPIRED,
        )


@dataclass
class EquipmentDeployment:
    """Tracks a hardware deployment task."""
    deployment_id: str
    venue:         str
    equipment_type: EquipmentType
    asset_tag:     str
    assigned_user: Optional[str]
    deployed_at:   Optional[datetime] = None
    configured:    bool = False
    ad_joined:     bool = False
    imaging_complete: bool = False
    notes:         List[str] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return self.configured and self.imaging_complete and (
            self.equipment_type not in (EquipmentType.DESKTOP, EquipmentType.LAPTOP)
            or self.ad_joined
        )

    @property
    def pending_steps(self) -> List[str]:
        steps = []
        if not self.imaging_complete:
            steps.append("imaging")
        if not self.ad_joined and self.equipment_type in (EquipmentType.DESKTOP, EquipmentType.LAPTOP):
            steps.append("ad_join")
        if not self.configured:
            steps.append("configuration")
        return steps


@dataclass
class DailyCheck:
    """A single daily operational check result."""
    check_id:    str
    venue:       str
    check_type:  CheckType
    result:      DiagnosticResult
    detail:      str
    checked_at:  datetime
    engineer:    str
    action_taken: Optional[str] = None

    @property
    def needs_follow_up(self) -> bool:
        return self.result == DiagnosticResult.FAIL and self.action_taken is None


# ---------------------------------------------------------------------------
# Sample data
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 4, 5, 9, 0, 0)

SAMPLE_TICKETS: List[SupportTicket] = [
    SupportTicket(
        ticket_id="TKT-001",
        title="All printers offline at Mayfair venue",
        description="Print server unreachable — all 4 printers offline since 08:00",
        venue="Mayfair",
        category=TicketCategory.PRINTER,
        priority=TicketPriority.P1_CRITICAL,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 8, 10, 0),
    ),
    SupportTicket(
        ticket_id="TKT-002",
        title="User cannot log in — account locked",
        description="Sarah Jenkins locked out of AD account after 5 failed attempts",
        venue="Covent Garden",
        category=TicketCategory.ACTIVE_DIRECTORY,
        priority=TicketPriority.P2_HIGH,
        status=TicketStatus.IN_PROGRESS,
        created_at=datetime(2026, 4, 5, 8, 30, 0),
        assigned_to="Niveditha",
    ),
    SupportTicket(
        ticket_id="TKT-003",
        title="Outlook not connecting to Exchange",
        description="User's Outlook showing 'Disconnected' — cannot send or receive emails",
        venue="Soho",
        category=TicketCategory.OFFICE_365,
        priority=TicketPriority.P2_HIGH,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 9, 0, 0),
    ),
    SupportTicket(
        ticket_id="TKT-004",
        title="Wireless drops on hospitality floor",
        description="SSID 'HospGuest' intermittently dropping on ground floor AP",
        venue="Mayfair",
        category=TicketCategory.NETWORKING,
        priority=TicketPriority.P3_MEDIUM,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 7, 0, 0),
    ),
    SupportTicket(
        ticket_id="TKT-005",
        title="New laptop setup request",
        description="New starter requires laptop imaging, AD join, and Office 365 activation",
        venue="Covent Garden",
        category=TicketCategory.HARDWARE,
        priority=TicketPriority.P3_MEDIUM,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 8, 0, 0),
        assigned_to="Niveditha",
    ),
    SupportTicket(
        ticket_id="TKT-006",
        title="VOIP handset no dial tone",
        description="Front desk handset not registering with PBX — no dial tone",
        venue="Soho",
        category=TicketCategory.VOIP,
        priority=TicketPriority.P2_HIGH,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 8, 45, 0),
    ),
    SupportTicket(
        ticket_id="TKT-007",
        title="Group Policy not applying on new device",
        description="Desktop joined domain but security GPO not applying — event ID 1085",
        venue="Mayfair",
        category=TicketCategory.ACTIVE_DIRECTORY,
        priority=TicketPriority.P3_MEDIUM,
        status=TicketStatus.IN_PROGRESS,
        created_at=datetime(2026, 4, 5, 7, 30, 0),
        assigned_to="Niveditha",
    ),
    SupportTicket(
        ticket_id="TKT-008",
        title="Monitor flickering intermittently",
        description="Display driver issue suspected — monitor flickers every 10-15 minutes",
        venue="Soho",
        category=TicketCategory.HARDWARE,
        priority=TicketPriority.P4_LOW,
        status=TicketStatus.OPEN,
        created_at=datetime(2026, 4, 5, 6, 0, 0),
    ),
]

SAMPLE_AD_DIAGNOSTICS: List[ADDiagnostic] = [
    ADDiagnostic(
        username="sarah.jenkins",
        venue="Covent Garden",
        issue_type=ADIssueType.ACCOUNT_LOCKED_OUT,
        result=DiagnosticResult.FAIL,
        detail="Account locked: 5 failed login attempts from workstation CG-PC-04",
        checked_at=_NOW,
        remediation="Unlock via ADUC, reset password, enable audit on CG-PC-04",
    ),
    ADDiagnostic(
        username="tom.harris",
        venue="Mayfair",
        issue_type=ADIssueType.GROUP_POLICY_NOT_APPLIED,
        result=DiagnosticResult.FAIL,
        detail="Security baseline GPO missing from rsop.msc — WMI filter mismatch",
        checked_at=_NOW,
        remediation="Run gpupdate /force, check WMI filter OS version match, verify OU placement",
    ),
    ADDiagnostic(
        username="lisa.wang",
        venue="Soho",
        issue_type=ADIssueType.EXCHANGE_MAILBOX_FULL,
        result=DiagnosticResult.WARNING,
        detail="Mailbox at 98% quota — user receiving NDR on large attachments",
        checked_at=_NOW,
        remediation="Increase quota or archive mailbox via Exchange Admin Center",
    ),
    ADDiagnostic(
        username="james.patel",
        venue="Mayfair",
        issue_type=ADIssueType.LICENSE_NOT_ASSIGNED,
        result=DiagnosticResult.FAIL,
        detail="Office 365 E3 licence unassigned — user cannot access Office apps",
        checked_at=_NOW,
        remediation="Assign licence via M365 Admin Center or PowerShell Set-MsolUserLicense",
    ),
]

SAMPLE_NETWORK_FAULTS: List[NetworkFault] = [
    NetworkFault(
        fault_id="NF-001",
        venue="Mayfair",
        fault_type=NetworkFaultType.DNS_RESOLUTION_FAILURE,
        affected="All workstations on VLAN 10",
        detail="DNS queries timing out — preferred DNS server 10.10.10.5 unreachable",
        detected_at=_NOW,
        remediation="Check DNS server service, verify forwarder 8.8.8.8 reachable, restart DNS service",
    ),
    NetworkFault(
        fault_id="NF-002",
        venue="Mayfair",
        fault_type=NetworkFaultType.WIRELESS_AUTH_FAILURE,
        affected="SSID HospGuest AP-GF-01",
        detail="ClearPass returning 802.1X reject for guest devices — certificate mismatch",
        detected_at=_NOW,
        remediation="Check ClearPass cert expiry, re-export root CA to AP, test with guest device",
    ),
    NetworkFault(
        fault_id="NF-003",
        venue="Soho",
        fault_type=NetworkFaultType.VOIP_CALL_QUALITY,
        affected="Front desk IP handsets (Ext 100-105)",
        detail="Jitter >40ms on SIP trunk — QoS DSCP marking not applied on HP Aruba switch port",
        detected_at=_NOW,
        remediation="Set DSCP EF (46) on switch port profile for VOIP VLAN, restart handsets",
    ),
    NetworkFault(
        fault_id="NF-004",
        venue="Covent Garden",
        fault_type=NetworkFaultType.FIREWALL_BLOCK,
        affected="POS terminals VLAN 30",
        detail="Sonicwall blocking outbound 443 from POS VLAN — access rule misconfiguration",
        detected_at=_NOW,
        resolved=False,
        remediation="Add explicit allow rule in Sonicwall from POS VLAN to WAN, log and verify",
    ),
]

SAMPLE_DEPLOYMENTS: List[EquipmentDeployment] = [
    EquipmentDeployment(
        deployment_id="DEP-001",
        venue="Covent Garden",
        equipment_type=EquipmentType.LAPTOP,
        asset_tag="CG-LT-015",
        assigned_user="new.starter@focusgroup.co.uk",
        imaging_complete=True,
        ad_joined=False,
        configured=False,
        notes=["Windows 11 Pro imaged", "Awaiting AD join and Office 365 activation"],
    ),
    EquipmentDeployment(
        deployment_id="DEP-002",
        venue="Mayfair",
        equipment_type=EquipmentType.PRINTER,
        asset_tag="MF-PR-003",
        assigned_user=None,
        imaging_complete=True,
        ad_joined=False,
        configured=False,
        notes=["HP LaserJet Pro M404n — driver install pending"],
    ),
    EquipmentDeployment(
        deployment_id="DEP-003",
        venue="Soho",
        equipment_type=EquipmentType.DESKTOP,
        asset_tag="SO-DT-007",
        assigned_user="bar.manager@focusgroup.co.uk",
        imaging_complete=True,
        ad_joined=True,
        configured=True,
        deployed_at=datetime(2026, 4, 4, 15, 0, 0),
        notes=["Deployment complete — user signed off"],
    ),
]

SAMPLE_DAILY_CHECKS: List[DailyCheck] = [
    DailyCheck(
        check_id="CHK-001",
        venue="Mayfair",
        check_type=CheckType.BACKUP_VERIFICATION,
        result=DiagnosticResult.PASS,
        detail="Veeam backup completed 04:15 — all 3 VMs backed up, no errors",
        checked_at=_NOW,
        engineer="Niveditha",
    ),
    DailyCheck(
        check_id="CHK-002",
        venue="Covent Garden",
        check_type=CheckType.BACKUP_VERIFICATION,
        result=DiagnosticResult.FAIL,
        detail="Backup job failed at 03:42 — insufficient storage on backup target",
        checked_at=_NOW,
        engineer="Niveditha",
        action_taken=None,
    ),
    DailyCheck(
        check_id="CHK-003",
        venue="Soho",
        check_type=CheckType.SECURITY_SCAN,
        result=DiagnosticResult.WARNING,
        detail="3 workstations with Windows Defender definitions >5 days old",
        checked_at=_NOW,
        engineer="Niveditha",
        action_taken="Triggered forced definition update via GPO",
    ),
    DailyCheck(
        check_id="CHK-004",
        venue="Mayfair",
        check_type=CheckType.PATCH_STATUS,
        result=DiagnosticResult.WARNING,
        detail="5 workstations missing KB5034441 — critical security patch",
        checked_at=_NOW,
        engineer="Niveditha",
        action_taken=None,
    ),
    DailyCheck(
        check_id="CHK-005",
        venue="Soho",
        check_type=CheckType.NETWORK_CONNECTIVITY,
        result=DiagnosticResult.PASS,
        detail="All switches responding to SNMP poll — no port errors detected",
        checked_at=_NOW,
        engineer="Niveditha",
    ),
]

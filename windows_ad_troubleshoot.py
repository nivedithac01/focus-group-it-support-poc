"""
Windows Desktop and Active Directory / Office 365 troubleshooting engine.

Simulates the diagnostic and remediation workflows an Onsite IT Technical
Support Engineer applies when investigating Windows/AD/Exchange issues across
hospitality venues.
"""

from typing import Dict, List, Optional
from models import (
    ADDiagnostic, ADIssueType, DiagnosticResult, WindowsDiagnostic,
    SAMPLE_AD_DIAGNOSTICS,
)


# ---------------------------------------------------------------------------
# Windows Desktop diagnostics
# ---------------------------------------------------------------------------

def diagnose_windows_desktop(
    device_name: str,
    venue: str,
    os_version: str,
    symptoms: List[str],
) -> List[WindowsDiagnostic]:
    """
    Run a set of Windows Desktop diagnostic checks based on reported symptoms.

    Returns a list of WindowsDiagnostic results with recommended remediations.
    """
    from datetime import datetime

    results = []
    now = datetime.utcnow()

    symptom_text = " ".join(s.lower() for s in symptoms)

    # Slow performance check
    if any(kw in symptom_text for kw in ("slow", "freezing", "hang", "unresponsive")):
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="CPU/Memory pressure",
            result=DiagnosticResult.WARNING,
            detail="Symptom suggests high resource usage. Check Task Manager for CPU/RAM consumers.",
            checked_at=now,
            remediation=(
                "Run: tasklist /v | findstr /i 'cpu'\n"
                "Check startup programs via msconfig\n"
                "Consider RAM upgrade if consistently >80% usage"
            ),
        ))

    # Blue screen / crash
    if any(kw in symptom_text for kw in ("bsod", "blue screen", "crash", "restart")):
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="System crash analysis",
            result=DiagnosticResult.FAIL,
            detail="BSOD/crash reported. Minidump analysis required.",
            checked_at=now,
            remediation=(
                "Check: C:\\Windows\\Minidump\\ for dump files\n"
                "Run: sfc /scannow\n"
                "Run: DISM /Online /Cleanup-Image /RestoreHealth\n"
                "Review Event Viewer: Windows Logs > System for critical errors"
            ),
        ))

    # Network connectivity
    if any(kw in symptom_text for kw in ("network", "internet", "wifi", "cannot connect", "no network")):
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="Network adapter / connectivity",
            result=DiagnosticResult.FAIL,
            detail="Network connectivity issue detected.",
            checked_at=now,
            remediation=(
                "Run: ipconfig /all — check IP, DNS, gateway\n"
                "Run: ping 8.8.8.8 — test internet reachability\n"
                "Run: nslookup google.com — test DNS resolution\n"
                "Run: netsh winsock reset && netsh int ip reset\n"
                "Check physical cable / Wi-Fi SSID association"
            ),
        ))

    # Printer issue
    if any(kw in symptom_text for kw in ("print", "printer", "spool")):
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="Print spooler service",
            result=DiagnosticResult.FAIL,
            detail="Printer/spooler issue reported.",
            checked_at=now,
            remediation=(
                "Run: net stop spooler && net start spooler\n"
                "Clear: C:\\Windows\\System32\\spool\\PRINTERS\\\n"
                "Reinstall driver: devmgmt.msc > Printers\n"
                "Check printer IP connectivity: ping <printer_ip>"
            ),
        ))

    # Windows Update
    if any(kw in symptom_text for kw in ("update", "patch", "outdated")):
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="Windows Update status",
            result=DiagnosticResult.WARNING,
            detail="Pending Windows updates detected.",
            checked_at=now,
            remediation=(
                "Run: wuauclt /detectnow /updatenow\n"
                "Or: Start > Settings > Windows Update > Check for updates\n"
                "Review WSUS/Group Policy if update deployment is managed centrally"
            ),
        ))

    # Default check if no specific symptom matched
    if not results:
        results.append(WindowsDiagnostic(
            device_name=device_name,
            venue=venue,
            os_version=os_version,
            check_name="General desktop health",
            result=DiagnosticResult.UNKNOWN,
            detail="No specific symptom pattern matched. Run general diagnostics.",
            checked_at=now,
            remediation=(
                "Run: sfc /scannow\n"
                "Check Event Viewer > Windows Logs > Application and System\n"
                "Review disk health: chkdsk /f\n"
                "Check temp files: cleanmgr"
            ),
        ))

    return results


# ---------------------------------------------------------------------------
# Active Directory / Office 365 diagnostics
# ---------------------------------------------------------------------------

ISSUE_REMEDIATIONS: Dict[ADIssueType, str] = {
    ADIssueType.ACCOUNT_LOCKED_OUT: (
        "Unlock in ADUC: right-click user > Properties > Account tab\n"
        "Or PowerShell: Unlock-ADAccount -Identity <username>\n"
        "Investigate lockout source: Get-ADUser -Filter {SamAccountName -eq '<username>'} "
        "| Get-ADUserResultantPasswordPolicy\n"
        "Check Event ID 4740 on Domain Controller for lockout workstation"
    ),
    ADIssueType.PASSWORD_EXPIRED: (
        "Reset via ADUC or PowerShell: Set-ADAccountPassword -Identity <username>\n"
        "Enable 'User must change password at next logon'\n"
        "Notify user via phone/Teams — email unavailable until password reset"
    ),
    ADIssueType.GROUP_POLICY_NOT_APPLIED: (
        "Run on affected machine: gpupdate /force\n"
        "Check RSoP: rsop.msc or gpresult /h C:\\temp\\gpresult.html /f\n"
        "Verify OU placement: ensure computer in correct OU\n"
        "Check WMI filter — confirm OS version condition matches device\n"
        "Check Event ID 1085/1129 in Application log for GP processing errors"
    ),
    ADIssueType.PROFILE_CORRUPTION: (
        "Boot to safe mode, rename corrupted profile folder in C:\\Users\\\n"
        "Or: reg delete HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\ProfileList\\<SID>\n"
        "Log in to regenerate profile — restore data from redirected folders (OneDrive/FileShare)\n"
        "Check for insufficient disk space as root cause"
    ),
    ADIssueType.EXCHANGE_MAILBOX_FULL: (
        "Increase quota: Exchange Admin Center > Recipients > Mailboxes > <user> > Mailbox Usage\n"
        "Or PowerShell: Set-Mailbox <username> -ProhibitSendQuota 10GB\n"
        "Archive old emails: Enable Online Archive, apply retention policy\n"
        "Advise user to empty Deleted Items and clean large attachments"
    ),
    ADIssueType.MFA_SETUP_FAILURE: (
        "Re-trigger MFA setup: Azure AD > Users > <user> > Authentication methods > Reset\n"
        "Verify user has Authenticator app installed\n"
        "Temporary bypass: Azure AD > Users > Multi-Factor Authentication > <user> > Allow once\n"
        "Check Conditional Access policies for any blocking rules"
    ),
    ADIssueType.LICENSE_NOT_ASSIGNED: (
        "M365 Admin Center: Users > Active Users > <user> > Licenses and Apps\n"
        "Or PowerShell: Set-MsolUserLicense -UserPrincipalName <upn> -AddLicenses <sku>\n"
        "Check licence availability: Billing > Licenses\n"
        "Allow 15-30 minutes for licence to propagate"
    ),
}


def diagnose_ad_issue(diagnostic: ADDiagnostic) -> ADDiagnostic:
    """Enrich an AD diagnostic result with a remediation plan."""
    if diagnostic.remediation is None:
        diagnostic.remediation = ISSUE_REMEDIATIONS.get(
            diagnostic.issue_type, "Refer to internal runbook or escalate to senior engineer."
        )
    return diagnostic


def diagnose_all_ad_issues(diagnostics: List[ADDiagnostic]) -> List[ADDiagnostic]:
    """Apply remediation to all AD diagnostics."""
    return [diagnose_ad_issue(d) for d in diagnostics]


def get_critical_ad_issues(diagnostics: List[ADDiagnostic]) -> List[ADDiagnostic]:
    """Return AD diagnostics that require immediate attention."""
    return [d for d in diagnostics if d.is_critical and d.result == DiagnosticResult.FAIL]


def compute_ad_health_summary(diagnostics: List[ADDiagnostic]) -> Dict:
    """Compute a summary of AD/O365 health across all venues."""
    total   = len(diagnostics)
    failing = sum(1 for d in diagnostics if d.result == DiagnosticResult.FAIL)
    warning = sum(1 for d in diagnostics if d.result == DiagnosticResult.WARNING)
    critical = len(get_critical_ad_issues(diagnostics))

    by_type: Dict[str, int] = {}
    for d in diagnostics:
        key = d.issue_type.value
        by_type[key] = by_type.get(key, 0) + 1

    return {
        "total_issues": total,
        "failing": failing,
        "warning": warning,
        "critical": critical,
        "by_issue_type": by_type,
        "health_score": max(0, 100 - (failing * 20) - (warning * 5)),
    }


def build_ad_investigation_report(diagnostics: List[ADDiagnostic]) -> str:
    """Generate a plain-text AD/O365 investigation report."""
    enriched = diagnose_all_ad_issues(diagnostics)
    summary  = compute_ad_health_summary(enriched)
    critical = get_critical_ad_issues(enriched)

    lines = [
        "=" * 60,
        "ACTIVE DIRECTORY / OFFICE 365 INVESTIGATION REPORT",
        "=" * 60,
        f"Total issues : {summary['total_issues']}",
        f"Failing      : {summary['failing']}",
        f"Warnings     : {summary['warning']}",
        f"Critical     : {summary['critical']}",
        f"Health score : {summary['health_score']}/100",
        "",
    ]

    if critical:
        lines.append("CRITICAL — IMMEDIATE ACTION REQUIRED:")
        for d in critical:
            lines.append(f"  ! {d.venue} | {d.username} | {d.issue_type.value}")
            lines.append(f"    Detail: {d.detail}")
            lines.append(f"    Fix: {d.remediation.split(chr(10))[0]}")
        lines.append("")

    lines.append("ALL ISSUES:")
    for d in enriched:
        status_icon = "✗" if d.result == DiagnosticResult.FAIL else "⚠"
        lines.append(
            f"  {status_icon} [{d.venue}] {d.username} — {d.issue_type.value} "
            f"({d.result.value})"
        )

    return "\n".join(lines)


if __name__ == "__main__":
    print(build_ad_investigation_report(SAMPLE_AD_DIAGNOSTICS))
    print()
    # Example Windows desktop diagnosis
    results = diagnose_windows_desktop(
        device_name="MF-PC-12",
        venue="Mayfair",
        os_version="Windows 11 Pro 23H2",
        symptoms=["slow performance", "network disconnects intermittently"],
    )
    for r in results:
        print(f"[{r.result.value.upper()}] {r.check_name}: {r.detail}")
        print(f"  Remediation: {r.remediation.split(chr(10))[0]}")

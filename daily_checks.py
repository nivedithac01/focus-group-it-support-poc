"""
Daily operational check scheduler and reporter.

Simulates the morning check routines an Onsite IT Technical Support
Engineer performs at each hospitality venue: backup verification,
security scans, patch status, network health, and AD replication.
"""

from datetime import datetime
from typing import Dict, List, Optional
from models import (
    DailyCheck, CheckType, DiagnosticResult,
    SAMPLE_DAILY_CHECKS,
)


def get_failed_checks(checks: List[DailyCheck]) -> List[DailyCheck]:
    """Return checks that failed and have no action taken yet."""
    return [c for c in checks if c.result == DiagnosticResult.FAIL]


def get_checks_needing_follow_up(checks: List[DailyCheck]) -> List[DailyCheck]:
    """Return failed checks that still need an action taken."""
    return [c for c in checks if c.needs_follow_up]


def get_checks_by_venue(
    checks: List[DailyCheck], venue: str
) -> List[DailyCheck]:
    """Return all checks for a specific venue."""
    return [c for c in checks if c.venue.lower() == venue.lower()]


def get_checks_by_type(
    checks: List[DailyCheck], check_type: CheckType
) -> List[DailyCheck]:
    """Return checks of a specific type."""
    return [c for c in checks if c.check_type == check_type]


def resolve_check(
    check: DailyCheck, action: str
) -> DailyCheck:
    """Record the action taken to resolve a failed check."""
    check.action_taken = action
    return check


def compute_check_summary(checks: List[DailyCheck]) -> Dict:
    """Compute overall health from the daily check results."""
    total    = len(checks)
    passed   = sum(1 for c in checks if c.result == DiagnosticResult.PASS)
    failed   = sum(1 for c in checks if c.result == DiagnosticResult.FAIL)
    warnings = sum(1 for c in checks if c.result == DiagnosticResult.WARNING)
    pending  = len(get_checks_needing_follow_up(checks))

    by_venue: Dict[str, Dict] = {}
    venues = sorted({c.venue for c in checks})
    for venue in venues:
        vc = get_checks_by_venue(checks, venue)
        by_venue[venue] = {
            "pass":    sum(1 for c in vc if c.result == DiagnosticResult.PASS),
            "fail":    sum(1 for c in vc if c.result == DiagnosticResult.FAIL),
            "warning": sum(1 for c in vc if c.result == DiagnosticResult.WARNING),
        }

    health_score = max(0, 100 - (failed * 25) - (warnings * 10) - (pending * 5))

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "warnings": warnings,
        "pending_actions": pending,
        "by_venue": by_venue,
        "health_score": health_score,
    }


def build_recommended_actions(checks: List[DailyCheck]) -> List[str]:
    """
    Generate a prioritised list of recommended actions based on check results.
    """
    actions = []

    for c in checks:
        if c.result == DiagnosticResult.FAIL and c.action_taken is None:
            if c.check_type == CheckType.BACKUP_VERIFICATION:
                actions.append(
                    f"[URGENT] [{c.venue}] Backup failed — investigate target storage, "
                    "retry backup job, escalate if backup target unreachable"
                )
            elif c.check_type == CheckType.SECURITY_SCAN:
                actions.append(
                    f"[HIGH] [{c.venue}] Security scan failed — review AV alerts, "
                    "check quarantine, run full scan on affected machines"
                )
            elif c.check_type == CheckType.PATCH_STATUS:
                actions.append(
                    f"[MEDIUM] [{c.venue}] Missing patches — trigger WSUS sync or "
                    "Windows Update, ensure devices rebooted after patch install"
                )
            elif c.check_type == CheckType.NETWORK_CONNECTIVITY:
                actions.append(
                    f"[URGENT] [{c.venue}] Network check failed — investigate switch/firewall, "
                    "create P1 ticket if site-impacting"
                )
            elif c.check_type == CheckType.AD_REPLICATION:
                actions.append(
                    f"[HIGH] [{c.venue}] AD replication failure — run repadmin /showrepl, "
                    "check DC connectivity and DNS resolution"
                )
            elif c.check_type == CheckType.DISK_HEALTH:
                actions.append(
                    f"[HIGH] [{c.venue}] Disk health warning — run chkdsk, check SMART data, "
                    "arrange replacement if drive failing"
                )
        elif c.result == DiagnosticResult.WARNING and c.action_taken is None:
            actions.append(
                f"[MONITOR] [{c.venue}] {c.check_type.value} — warning: {c.detail[:60]}..."
            )

    return actions


def build_daily_check_report(checks: List[DailyCheck]) -> str:
    """Generate a plain-text daily operational check report."""
    summary = compute_check_summary(checks)
    actions = build_recommended_actions(checks)
    pending = get_checks_needing_follow_up(checks)

    lines = [
        "=" * 60,
        "DAILY OPERATIONAL CHECKS REPORT",
        "=" * 60,
        f"Checks run     : {summary['total']}",
        f"Passed         : {summary['passed']}",
        f"Failed         : {summary['failed']}",
        f"Warnings       : {summary['warnings']}",
        f"Pending actions: {summary['pending_actions']}",
        f"Health score   : {summary['health_score']}/100",
        "",
    ]

    lines.append("BY VENUE:")
    for venue, stats in summary["by_venue"].items():
        lines.append(
            f"  {venue}: {stats['pass']} pass, {stats['fail']} fail, {stats['warning']} warning"
        )
    lines.append("")

    if actions:
        lines.append("RECOMMENDED ACTIONS (priority order):")
        for action in actions:
            lines.append(f"  • {action}")
        lines.append("")

    lines.append("FULL CHECK LOG:")
    for c in checks:
        icon = {"pass": "✓", "fail": "✗", "warning": "⚠", "unknown": "?"}.get(
            c.result.value, "?"
        )
        action_note = f" [Action: {c.action_taken}]" if c.action_taken else ""
        lines.append(
            f"  {icon} [{c.venue}] {c.check_type.value}: {c.detail[:55]}...{action_note}"
        )

    return "\n".join(lines)


if __name__ == "__main__":
    print(build_daily_check_report(SAMPLE_DAILY_CHECKS))

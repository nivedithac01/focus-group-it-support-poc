"""
Equipment deployment tracker for onsite MSP support.

Manages the lifecycle of hardware deployments across hospitality venues:
imaging, AD join, configuration, and sign-off.
"""

from datetime import datetime
from typing import Dict, List, Optional
from models import (
    EquipmentDeployment, EquipmentType,
    SAMPLE_DEPLOYMENTS,
)


def get_pending_deployments(deployments: List[EquipmentDeployment]) -> List[EquipmentDeployment]:
    """Return deployments that are not yet complete."""
    return [d for d in deployments if not d.is_complete]


def get_deployments_by_venue(
    deployments: List[EquipmentDeployment], venue: str
) -> List[EquipmentDeployment]:
    """Return all deployments for a specific venue."""
    return [d for d in deployments if d.venue.lower() == venue.lower()]


def get_deployments_by_type(
    deployments: List[EquipmentDeployment], equipment_type: EquipmentType
) -> List[EquipmentDeployment]:
    """Return deployments of a specific equipment type."""
    return [d for d in deployments if d.equipment_type == equipment_type]


def advance_deployment(
    deployment: EquipmentDeployment, step: str, engineer: str
) -> EquipmentDeployment:
    """
    Mark a deployment step as complete.

    Valid steps: 'imaging', 'ad_join', 'configuration', 'complete'
    """
    step = step.lower()
    if step == "imaging":
        deployment.imaging_complete = True
        deployment.notes.append(f"Imaging complete — {engineer}")
    elif step == "ad_join":
        deployment.ad_joined = True
        deployment.notes.append(f"AD join complete — {engineer}")
    elif step == "configuration":
        deployment.configured = True
        deployment.notes.append(f"Configuration complete — {engineer}")
    elif step == "complete":
        deployment.imaging_complete = True
        deployment.ad_joined = True
        deployment.configured = True
        deployment.deployed_at = datetime.utcnow()
        deployment.notes.append(f"Deployment signed off — {engineer}")
    else:
        raise ValueError(f"Unknown deployment step: {step}")
    return deployment


def build_deployment_checklist(deployment: EquipmentDeployment) -> List[str]:
    """
    Return an ordered checklist of tasks for completing a deployment.
    Each item is a step description.
    """
    checklist = []

    if deployment.equipment_type in (EquipmentType.DESKTOP, EquipmentType.LAPTOP):
        if not deployment.imaging_complete:
            checklist.append(f"[ ] Image device {deployment.asset_tag} with approved Windows build")
        if not deployment.ad_joined:
            checklist.append(f"[ ] Join {deployment.asset_tag} to domain (AD)")
        if not deployment.configured:
            checklist.append(
                f"[ ] Configure: Office 365 activation, WSUS update, antivirus, mapped drives"
            )
    elif deployment.equipment_type == EquipmentType.PRINTER:
        if not deployment.configured:
            checklist.append(f"[ ] Install printer driver and set static IP on {deployment.asset_tag}")
            checklist.append(f"[ ] Add printer to print server and test from 3 workstations")
    elif deployment.equipment_type == EquipmentType.PHONE:
        if not deployment.configured:
            checklist.append(f"[ ] Register VOIP handset {deployment.asset_tag} with PBX")
            checklist.append(f"[ ] Test inbound/outbound call quality and set DSCP QoS")
    else:
        if not deployment.configured:
            checklist.append(f"[ ] Configure {deployment.equipment_type.value} {deployment.asset_tag}")

    if deployment.assigned_user and not deployment.is_complete:
        checklist.append(f"[ ] User handover and orientation for {deployment.assigned_user}")

    if not checklist:
        checklist.append(f"[x] {deployment.asset_tag} fully deployed — no pending steps")

    return checklist


def compute_deployment_summary(deployments: List[EquipmentDeployment]) -> Dict:
    """Summarise deployment status across all venues."""
    total     = len(deployments)
    complete  = sum(1 for d in deployments if d.is_complete)
    pending   = total - complete

    by_type: Dict[str, int] = {}
    for d in deployments:
        key = d.equipment_type.value
        by_type[key] = by_type.get(key, 0) + 1

    by_venue: Dict[str, int] = {}
    for d in get_pending_deployments(deployments):
        by_venue[d.venue] = by_venue.get(d.venue, 0) + 1

    return {
        "total": total,
        "complete": complete,
        "pending": pending,
        "by_type": by_type,
        "pending_by_venue": by_venue,
    }


def build_deployment_report(deployments: List[EquipmentDeployment]) -> str:
    """Generate a plain-text equipment deployment status report."""
    summary = compute_deployment_summary(deployments)
    pending = get_pending_deployments(deployments)

    lines = [
        "=" * 60,
        "EQUIPMENT DEPLOYMENT STATUS REPORT",
        "=" * 60,
        f"Total       : {summary['total']}",
        f"Complete    : {summary['complete']}",
        f"Pending     : {summary['pending']}",
        "",
    ]

    if pending:
        lines.append("PENDING DEPLOYMENTS (action required):")
        for d in pending:
            lines.append(f"\n  [{d.venue}] {d.asset_tag} — {d.equipment_type.value}")
            if d.assigned_user:
                lines.append(f"    Assigned to: {d.assigned_user}")
            lines.append(f"    Pending steps: {', '.join(d.pending_steps) or 'none'}")
            for item in build_deployment_checklist(d):
                lines.append(f"    {item}")

    return "\n".join(lines)


if __name__ == "__main__":
    print(build_deployment_report(SAMPLE_DEPLOYMENTS))

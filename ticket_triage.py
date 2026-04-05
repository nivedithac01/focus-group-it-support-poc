"""
Ticket triage engine for multi-venue IT support.

Handles ticket prioritisation, SLA tracking, venue-based routing,
and escalation logic for the Focus Group onsite support model.
"""

from typing import Dict, List, Optional
from models import (
    SupportTicket, TicketPriority, TicketStatus, TicketCategory,
    SAMPLE_TICKETS,
)


def get_open_tickets(tickets: List[SupportTicket]) -> List[SupportTicket]:
    """Return all tickets that are not resolved or closed."""
    return [t for t in tickets if t.is_open]


def get_tickets_by_venue(
    tickets: List[SupportTicket], venue: str
) -> List[SupportTicket]:
    """Return all tickets for a specific venue."""
    return [t for t in tickets if t.venue.lower() == venue.lower()]


def get_tickets_by_priority(
    tickets: List[SupportTicket], priority: TicketPriority
) -> List[SupportTicket]:
    """Return tickets matching a given priority."""
    return [t for t in tickets if t.priority == priority]


def get_tickets_by_category(
    tickets: List[SupportTicket], category: TicketCategory
) -> List[SupportTicket]:
    """Return tickets matching a given category."""
    return [t for t in tickets if t.category == category]


def get_breached_sla_tickets(tickets: List[SupportTicket]) -> List[SupportTicket]:
    """Return open tickets that have breached their SLA target."""
    return [t for t in tickets if t.is_open and not t.within_sla]


def get_escalation_candidates(tickets: List[SupportTicket]) -> List[SupportTicket]:
    """Return P1 tickets that should be escalated to senior engineer."""
    return [t for t in tickets if t.needs_escalation]


def build_priority_queue(tickets: List[SupportTicket]) -> List[SupportTicket]:
    """
    Sort open tickets into a work queue.

    Ordering:
      1. Priority (P1 first)
      2. SLA breach risk (soonest breach first)
      3. Age (oldest first)
    """
    open_tickets = get_open_tickets(tickets)

    def sort_key(t: SupportTicket):
        sla_remaining = t.sla_target_hours - t.age_hours
        return (t.priority.value, sla_remaining, -t.age_hours)

    return sorted(open_tickets, key=sort_key)


def assign_ticket(
    ticket: SupportTicket, engineer: str
) -> SupportTicket:
    """Assign a ticket to an engineer and move to IN_PROGRESS."""
    ticket.assigned_to = engineer
    ticket.status = TicketStatus.IN_PROGRESS
    ticket.notes.append(f"Assigned to {engineer}")
    return ticket


def escalate_ticket(
    ticket: SupportTicket, reason: str, escalate_to: str = "Senior Engineer"
) -> SupportTicket:
    """Escalate a ticket with a reason."""
    ticket.status = TicketStatus.ESCALATED
    ticket.notes.append(f"Escalated to {escalate_to}: {reason}")
    return ticket


def compute_sla_summary(tickets: List[SupportTicket]) -> Dict:
    """Compute SLA compliance metrics across all open tickets."""
    open_t = get_open_tickets(tickets)
    if not open_t:
        return {"open": 0, "within_sla": 0, "breached": 0, "compliance_pct": 100.0}

    within = sum(1 for t in open_t if t.within_sla)
    breached = len(open_t) - within

    by_priority: Dict[str, Dict] = {}
    for priority in TicketPriority:
        pt = get_tickets_by_priority(open_t, priority)
        by_priority[priority.name] = {
            "count": len(pt),
            "within_sla": sum(1 for t in pt if t.within_sla),
            "breached": sum(1 for t in pt if not t.within_sla),
        }

    return {
        "open": len(open_t),
        "within_sla": within,
        "breached": breached,
        "compliance_pct": round(within / len(open_t) * 100, 1),
        "by_priority": by_priority,
    }


def compute_venue_summary(tickets: List[SupportTicket]) -> Dict[str, Dict]:
    """Compute per-venue ticket statistics."""
    venues = sorted({t.venue for t in tickets})
    summary = {}
    for venue in venues:
        vt = get_tickets_by_venue(tickets, venue)
        open_t = [t for t in vt if t.is_open]
        summary[venue] = {
            "total": len(vt),
            "open": len(open_t),
            "p1": sum(1 for t in open_t if t.priority == TicketPriority.P1_CRITICAL),
            "breached": sum(1 for t in open_t if not t.within_sla),
        }
    return summary


def build_daily_triage_report(tickets: List[SupportTicket]) -> str:
    """Generate a plain-text daily triage report."""
    queue = build_priority_queue(tickets)
    sla   = compute_sla_summary(tickets)
    venues = compute_venue_summary(tickets)
    escalations = get_escalation_candidates(tickets)

    lines = [
        "=" * 60,
        "FOCUS GROUP DAILY TICKET TRIAGE REPORT",
        "=" * 60,
        f"Open tickets : {sla['open']}",
        f"Within SLA   : {sla['within_sla']}",
        f"SLA breached : {sla['breached']}",
        f"Compliance   : {sla['compliance_pct']}%",
        "",
        "WORK QUEUE (priority order):",
    ]
    for i, t in enumerate(queue, 1):
        sla_flag = "" if t.within_sla else " [SLA BREACH]"
        lines.append(
            f"  {i}. [{t.priority.name}] {t.ticket_id} — {t.venue} — {t.title}{sla_flag}"
        )

    if escalations:
        lines.append("")
        lines.append("ESCALATIONS REQUIRED:")
        for t in escalations:
            lines.append(f"  ! {t.ticket_id} — {t.title} (age: {t.age_hours:.1f}h)")

    lines.append("")
    lines.append("BY VENUE:")
    for venue, stats in venues.items():
        lines.append(
            f"  {venue}: {stats['open']} open, {stats['p1']} P1, {stats['breached']} breached"
        )

    return "\n".join(lines)


if __name__ == "__main__":
    print(build_daily_triage_report(SAMPLE_TICKETS))

"""Tests for ticket triage engine."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime, timedelta
import pytest
from models import (
    SupportTicket, TicketPriority, TicketStatus, TicketCategory,
    SAMPLE_TICKETS,
)
from ticket_triage import (
    get_open_tickets, get_tickets_by_venue, get_tickets_by_priority,
    get_tickets_by_category, get_breached_sla_tickets, get_escalation_candidates,
    build_priority_queue, assign_ticket, escalate_ticket,
    compute_sla_summary, compute_venue_summary, build_daily_triage_report,
)


def _ticket(ticket_id, priority, status=TicketStatus.OPEN, hours_ago=1, venue="TestVenue",
            category=TicketCategory.WINDOWS_DESKTOP):
    return SupportTicket(
        ticket_id=ticket_id, title=f"Ticket {ticket_id}", description="",
        venue=venue, category=category, priority=priority,
        status=status,
        created_at=datetime.utcnow() - timedelta(hours=hours_ago),
    )


class TestGetOpenTickets:
    def test_returns_open(self):
        t = _ticket("T1", TicketPriority.P3_MEDIUM, TicketStatus.OPEN)
        assert t in get_open_tickets([t])

    def test_returns_in_progress(self):
        t = _ticket("T2", TicketPriority.P3_MEDIUM, TicketStatus.IN_PROGRESS)
        assert t in get_open_tickets([t])

    def test_excludes_resolved(self):
        t = _ticket("T3", TicketPriority.P3_MEDIUM, TicketStatus.RESOLVED)
        assert t not in get_open_tickets([t])

    def test_excludes_closed(self):
        t = _ticket("T4", TicketPriority.P3_MEDIUM, TicketStatus.CLOSED)
        assert t not in get_open_tickets([t])

    def test_empty_input(self):
        assert get_open_tickets([]) == []


class TestGetTicketsByVenue:
    def test_filters_by_venue(self):
        t1 = _ticket("T1", TicketPriority.P3_MEDIUM, venue="Mayfair")
        t2 = _ticket("T2", TicketPriority.P3_MEDIUM, venue="Soho")
        result = get_tickets_by_venue([t1, t2], "Mayfair")
        assert t1 in result
        assert t2 not in result

    def test_case_insensitive(self):
        t = _ticket("T1", TicketPriority.P3_MEDIUM, venue="Mayfair")
        assert t in get_tickets_by_venue([t], "mayfair")

    def test_empty_result(self):
        t = _ticket("T1", TicketPriority.P3_MEDIUM, venue="Mayfair")
        assert get_tickets_by_venue([t], "Unknown") == []


class TestGetTicketsByPriority:
    def test_filters_by_priority(self):
        p1 = _ticket("T1", TicketPriority.P1_CRITICAL)
        p3 = _ticket("T2", TicketPriority.P3_MEDIUM)
        result = get_tickets_by_priority([p1, p3], TicketPriority.P1_CRITICAL)
        assert p1 in result
        assert p3 not in result


class TestGetTicketsByCategory:
    def test_filters_by_category(self):
        t1 = _ticket("T1", TicketPriority.P2_HIGH, category=TicketCategory.NETWORKING)
        t2 = _ticket("T2", TicketPriority.P2_HIGH, category=TicketCategory.PRINTER)
        result = get_tickets_by_category([t1, t2], TicketCategory.NETWORKING)
        assert t1 in result
        assert t2 not in result


class TestBreachedSlaTickets:
    def test_breached_p1_old(self):
        t = _ticket("T1", TicketPriority.P1_CRITICAL, hours_ago=2)
        assert t in get_breached_sla_tickets([t])

    def test_not_breached_p1_fresh(self):
        t = _ticket("T1", TicketPriority.P1_CRITICAL, hours_ago=0)
        assert t not in get_breached_sla_tickets([t])

    def test_resolved_not_in_result(self):
        t = _ticket("T1", TicketPriority.P1_CRITICAL, hours_ago=5,
                    status=TicketStatus.RESOLVED)
        assert t not in get_breached_sla_tickets([t])


class TestBuildPriorityQueue:
    def test_p1_before_p3(self):
        p1 = _ticket("T1", TicketPriority.P1_CRITICAL, hours_ago=0)
        p3 = _ticket("T2", TicketPriority.P3_MEDIUM, hours_ago=0)
        queue = build_priority_queue([p3, p1])
        assert queue[0].ticket_id == "T1"
        assert queue[1].ticket_id == "T2"

    def test_excludes_closed(self):
        closed = _ticket("T1", TicketPriority.P1_CRITICAL, status=TicketStatus.CLOSED)
        queue = build_priority_queue([closed])
        assert queue == []

    def test_returns_all_open(self):
        tickets = [_ticket(f"T{i}", TicketPriority.P3_MEDIUM) for i in range(5)]
        assert len(build_priority_queue(tickets)) == 5


class TestAssignTicket:
    def test_assigns_engineer(self):
        t = _ticket("T1", TicketPriority.P2_HIGH)
        result = assign_ticket(t, "Niveditha")
        assert result.assigned_to == "Niveditha"
        assert result.status == TicketStatus.IN_PROGRESS

    def test_adds_note(self):
        t = _ticket("T1", TicketPriority.P2_HIGH)
        result = assign_ticket(t, "Niveditha")
        assert any("Niveditha" in n for n in result.notes)


class TestEscalateTicket:
    def test_escalates_status(self):
        t = _ticket("T1", TicketPriority.P1_CRITICAL)
        result = escalate_ticket(t, "Unresolved after 30 minutes")
        assert result.status == TicketStatus.ESCALATED

    def test_adds_escalation_note(self):
        t = _ticket("T1", TicketPriority.P1_CRITICAL)
        result = escalate_ticket(t, "Site down")
        assert any("Site down" in n for n in result.notes)


class TestComputeSlaSummary:
    def test_empty_returns_100_pct(self):
        result = compute_sla_summary([])
        assert result["compliance_pct"] == 100.0

    def test_counts_open(self):
        tickets = [_ticket(f"T{i}", TicketPriority.P3_MEDIUM) for i in range(3)]
        result = compute_sla_summary(tickets)
        assert result["open"] == 3

    def test_by_priority_populated(self):
        tickets = [_ticket("T1", TicketPriority.P1_CRITICAL)]
        result = compute_sla_summary(tickets)
        assert "P1_CRITICAL" in result["by_priority"]


class TestComputeVenueSummary:
    def test_venue_in_summary(self):
        t = _ticket("T1", TicketPriority.P2_HIGH, venue="Mayfair")
        result = compute_venue_summary([t])
        assert "Mayfair" in result

    def test_venue_open_count(self):
        t1 = _ticket("T1", TicketPriority.P2_HIGH, venue="Mayfair")
        t2 = _ticket("T2", TicketPriority.P3_MEDIUM, venue="Mayfair")
        result = compute_venue_summary([t1, t2])
        assert result["Mayfair"]["open"] == 2


class TestBuildDailyTriageReport:
    def test_report_is_string(self):
        report = build_daily_triage_report(SAMPLE_TICKETS)
        assert isinstance(report, str)

    def test_report_contains_header(self):
        report = build_daily_triage_report(SAMPLE_TICKETS)
        assert "TRIAGE" in report.upper()

    def test_report_contains_venue(self):
        report = build_daily_triage_report(SAMPLE_TICKETS)
        assert "Mayfair" in report

    def test_report_with_empty_tickets(self):
        report = build_daily_triage_report([])
        assert isinstance(report, str)


class TestSampleDataTriage:
    def test_open_tickets_count(self):
        open_t = get_open_tickets(SAMPLE_TICKETS)
        assert len(open_t) >= 6

    def test_p1_ticket_exists(self):
        p1 = get_tickets_by_priority(SAMPLE_TICKETS, TicketPriority.P1_CRITICAL)
        assert len(p1) >= 1

    def test_venue_mayfair_has_tickets(self):
        mayfair = get_tickets_by_venue(SAMPLE_TICKETS, "Mayfair")
        assert len(mayfair) >= 2

"""Tests for equipment deployment tracker."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import datetime
import pytest
from models import EquipmentDeployment, EquipmentType, SAMPLE_DEPLOYMENTS
from equipment_deployment import (
    get_pending_deployments, get_deployments_by_venue, get_deployments_by_type,
    advance_deployment, build_deployment_checklist, compute_deployment_summary,
    build_deployment_report,
)


def make_deployment(equipment_type=EquipmentType.LAPTOP, venue="TestVenue",
                    imaging=False, ad=False, configured=False) -> EquipmentDeployment:
    return EquipmentDeployment(
        deployment_id="DEP-TEST", venue=venue, equipment_type=equipment_type,
        asset_tag="TEST-01", assigned_user=None,
        imaging_complete=imaging, ad_joined=ad, configured=configured,
    )


class TestGetPendingDeployments:
    def test_returns_incomplete(self):
        d = make_deployment()
        assert d in get_pending_deployments([d])

    def test_excludes_complete(self):
        d = make_deployment(imaging=True, ad=True, configured=True)
        assert d not in get_pending_deployments([d])

    def test_printer_complete_without_ad(self):
        d = make_deployment(EquipmentType.PRINTER, imaging=True, ad=False, configured=True)
        assert d not in get_pending_deployments([d])


class TestGetDeploymentsByVenue:
    def test_filters_by_venue(self):
        d1 = make_deployment(venue="Mayfair")
        d2 = make_deployment(venue="Soho")
        result = get_deployments_by_venue([d1, d2], "Mayfair")
        assert d1 in result
        assert d2 not in result

    def test_case_insensitive(self):
        d = make_deployment(venue="Mayfair")
        assert d in get_deployments_by_venue([d], "mayfair")


class TestGetDeploymentsByType:
    def test_filters_by_type(self):
        laptop = make_deployment(EquipmentType.LAPTOP)
        printer = make_deployment(EquipmentType.PRINTER)
        result = get_deployments_by_type([laptop, printer], EquipmentType.LAPTOP)
        assert laptop in result
        assert printer not in result


class TestAdvanceDeployment:
    def test_imaging_step(self):
        d = make_deployment()
        result = advance_deployment(d, "imaging", "Niveditha")
        assert result.imaging_complete is True
        assert any("Imaging" in n for n in result.notes)

    def test_ad_join_step(self):
        d = make_deployment()
        result = advance_deployment(d, "ad_join", "Niveditha")
        assert result.ad_joined is True

    def test_configuration_step(self):
        d = make_deployment()
        result = advance_deployment(d, "configuration", "Niveditha")
        assert result.configured is True

    def test_complete_step_marks_all(self):
        d = make_deployment()
        result = advance_deployment(d, "complete", "Niveditha")
        assert result.imaging_complete is True
        assert result.ad_joined is True
        assert result.configured is True
        assert result.deployed_at is not None

    def test_complete_adds_note(self):
        d = make_deployment()
        result = advance_deployment(d, "complete", "Niveditha")
        assert any("signed off" in n for n in result.notes)

    def test_invalid_step_raises(self):
        d = make_deployment()
        with pytest.raises(ValueError):
            advance_deployment(d, "unknown_step", "eng")


class TestBuildDeploymentChecklist:
    def test_laptop_needs_imaging(self):
        d = make_deployment(EquipmentType.LAPTOP)
        checklist = build_deployment_checklist(d)
        assert any("image" in item.lower() or "imaging" in item.lower() for item in checklist)

    def test_laptop_needs_ad_join(self):
        d = make_deployment(EquipmentType.LAPTOP, imaging=True)
        checklist = build_deployment_checklist(d)
        assert any("AD" in item or "ad_join" in item.lower() for item in checklist)

    def test_laptop_complete_empty_pending(self):
        d = make_deployment(EquipmentType.LAPTOP, imaging=True, ad=True, configured=True)
        checklist = build_deployment_checklist(d)
        assert len(checklist) == 1
        assert "[x]" in checklist[0]

    def test_printer_no_ad_in_checklist(self):
        d = make_deployment(EquipmentType.PRINTER)
        checklist = build_deployment_checklist(d)
        # Printer should not require AD join
        assert not any("ad_join" in item.lower() for item in checklist)


class TestComputeDeploymentSummary:
    def test_counts_total(self):
        deps = [make_deployment() for _ in range(3)]
        summary = compute_deployment_summary(deps)
        assert summary["total"] == 3

    def test_counts_complete(self):
        complete = make_deployment(imaging=True, ad=True, configured=True)
        pending  = make_deployment()
        summary = compute_deployment_summary([complete, pending])
        assert summary["complete"] == 1
        assert summary["pending"] == 1

    def test_by_type_populated(self):
        d = make_deployment(EquipmentType.LAPTOP)
        summary = compute_deployment_summary([d])
        assert "laptop" in summary["by_type"]

    def test_pending_by_venue_populated(self):
        d = make_deployment(venue="Mayfair")
        summary = compute_deployment_summary([d])
        assert "Mayfair" in summary["pending_by_venue"]


class TestBuildDeploymentReport:
    def test_returns_string(self):
        report = build_deployment_report(SAMPLE_DEPLOYMENTS)
        assert isinstance(report, str)

    def test_report_contains_header(self):
        report = build_deployment_report(SAMPLE_DEPLOYMENTS)
        assert "DEPLOYMENT" in report.upper()

    def test_pending_shown(self):
        d = make_deployment(venue="Soho")
        report = build_deployment_report([d])
        assert "PENDING" in report.upper()

    def test_complete_deployment_not_pending(self):
        d = make_deployment(imaging=True, ad=True, configured=True)
        report = build_deployment_report([d])
        assert "PENDING DEPLOYMENTS" not in report


class TestSampleDeployments:
    def test_sample_deployments_count(self):
        assert len(SAMPLE_DEPLOYMENTS) == 3

    def test_one_complete(self):
        complete = [d for d in SAMPLE_DEPLOYMENTS if d.is_complete]
        assert len(complete) == 1

    def test_two_pending(self):
        pending = get_pending_deployments(SAMPLE_DEPLOYMENTS)
        assert len(pending) == 2

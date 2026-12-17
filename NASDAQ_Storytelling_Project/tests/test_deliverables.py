"""Phase 8: every required deliverable exists and is non-empty."""
import main


def test_all_phase8_deliverables_present():
    assert main.missing_deliverables() == []


def test_final_report_covers_every_explanation():
    text = (main.ROOT / "FINAL_REPORT.md").read_text(encoding="utf-8")
    for heading in ("Analytical methodology", "potential insights", "Why this story", "Preattentive attributes",
                    "Gestalt principles", "Colour accessibility", "Limitations", "Future improvements"):
        assert heading in text, heading

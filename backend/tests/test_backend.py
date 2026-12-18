"""Automated integration tests for AccessUA Nigeria backend services & database."""

import os
import tempfile
import unittest
from pathlib import Path

from backend.database import init_db
from backend.services import analytics_service, audits_service, notes_service


class AccessUABackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_accessua.db"
        os.environ["ACCESSUA_DB_PATH"] = str(self.db_path)
        init_db()

    def tearDown(self):
        self.tmp_dir.cleanup()
        os.environ.pop("ACCESSUA_DB_PATH", None)

    def test_baseline_overview_and_sample_ingestion(self):
        overview = analytics_service.get_overview_analytics()
        self.assertEqual(overview["status"]["mode"], "baseline")
        self.assertEqual(overview["kpis"]["adult_prevalence_pct"], 11.4)
        self.assertEqual(len(overview["domains"]["labels"]), 6)

        # Ingest bundled 150-row sample CSV
        custom = analytics_service.load_bundled_sample_microdata()
        self.assertEqual(custom["status"]["mode"], "custom")
        self.assertEqual(custom["status"]["record_count"], 150)
        self.assertEqual(len(custom["regions"]["ua_score"]["data"]), 6)

        # Reset back to baseline
        reset = analytics_service.reset_to_baseline()
        self.assertEqual(reset["status"]["mode"], "baseline")
        self.assertEqual(reset["status"]["record_count"], 0)

    def test_csv_template_roundtrip(self):
        template_csv = analytics_service.generate_csv_template()
        ingested = analytics_service.ingest_microdata_csv(template_csv)
        self.assertEqual(ingested["status"]["record_count"], 3)

    def test_parity_metrics(self):
        res = analytics_service.compute_parity_metrics(58.4, 31.6)
        self.assertAlmostEqual(res["absolute_gap_pp"], -26.8, places=1)
        self.assertAlmostEqual(res["parity_index_dpi"], 0.541, places=2)
        self.assertIsNotNone(res["relative_odds_ratio"])

    def test_notes_crud(self):
        initial_notes = notes_service.list_notes()
        self.assertGreaterEqual(len(initial_notes), 2)

        created = notes_service.create_note(
            "Enugu DHS Weighting", "Stata/R Syntax", "svyset v021 [pweight=v005], strata(v022)"
        )
        self.assertEqual(created["category"], "Stata/R Syntax")

        updated = notes_service.update_note(created["id"], title="Updated DHS Weighting")
        self.assertEqual(updated["title"], "Updated DHS Weighting")

        self.assertTrue(notes_service.delete_note(created["id"]))
        self.assertIsNone(notes_service.get_note(created["id"]))

    def test_nsukka_audits_and_exports(self):
        presets = audits_service.list_presets()
        self.assertEqual(len(presets), 4)

        audit = audits_service.create_audit(
            {
                "preset_key": "community_hub",
                "facility_name": "Nsukka Town Digital Hub",
                "lga": "Nsukka LGA, Enugu",
                "auditor_name": "Field Team Alpha",
                "physical": 80,
                "assistive_tech": 70,
                "connectivity": 85,
                "staff_policy": 75,
                "field_notes": "Solar inverter upgraded.",
            }
        )
        self.assertEqual(audit["composite_score"], 78)
        self.assertIn("Strong Readiness", audit["readiness_tier"])

        txt_report = audits_service.format_audit_report_txt(audit)
        self.assertIn("Nsukka Town Digital Hub", txt_report)

        csv_export = audits_service.export_all_audits_csv()
        self.assertIn("Nsukka Town Digital Hub", csv_export)

        self.assertTrue(audits_service.delete_audit(audit["id"]))


if __name__ == "__main__":
    unittest.main()

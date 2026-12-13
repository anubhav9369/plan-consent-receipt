import copy
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from plan_consent_receipt import (  # noqa: E402
    ConsentError, build_receipt, fingerprint, is_expired, render_text,
    step_label,
)

PLAN = {"id": "email-weekly-summary", "steps": [
    {"id": "read_inbox", "read_only": True},
    {"id": "draft_reply"},
    {"id": "send_email", "irreversible": True},
]}
TRACE = [
    {"kind": "proposed", "ts": "2026-12-13T09:00:00+05:30"},
    {"kind": "approved", "ts": "2026-12-13T09:05:00+05:30", "by": "Anubhav Verma"},
]


class TestConsentReceipt(unittest.TestCase):
    def receipt(self, **kw):
        return build_receipt(copy.deepcopy(PLAN), copy.deepcopy(TRACE),
                             "Anubhav Verma", **kw)

    def test_receipt_names_plan_and_approver(self):
        r = self.receipt()
        self.assertEqual(r["plan_id"], "email-weekly-summary")
        self.assertEqual(r["approver"], "Anubhav Verma")

    def test_scope_labels_each_step(self):
        labels = [s["label"] for s in self.receipt()["scope"]]
        self.assertEqual(labels, ["read-only", "reversible", "IRREVERSIBLE"])

    def test_irreversible_steps_named_separately(self):
        self.assertEqual(self.receipt()["irreversible_steps"], ["send_email"])

    def test_expiry_is_ttl_after_approval(self):
        r = self.receipt(ttl_hours=24)
        start = datetime.fromisoformat(r["approved_at"])
        end = datetime.fromisoformat(r["expires_at"])
        self.assertEqual(end - start, timedelta(hours=24))

    def test_no_approval_raises(self):
        with self.assertRaises(ConsentError):
            build_receipt(PLAN, [{"kind": "proposed"}], "Anubhav Verma")

    def test_rejection_voids_earlier_approval(self):
        trace = TRACE + [{"kind": "rejected", "ts": "2026-12-13T10:00:00+05:30"}]
        with self.assertRaises(ConsentError):
            build_receipt(PLAN, trace, "Anubhav Verma")

    def test_reapproval_after_rejection_works(self):
        trace = TRACE + [{"kind": "rejected"},
                         {"kind": "approved", "ts": "2026-12-13T11:00:00+05:30"}]
        r = build_receipt(PLAN, trace, "Anubhav Verma")
        self.assertIn("11:00", r["approved_at"])

    def test_empty_plan_raises(self):
        with self.assertRaises(ConsentError):
            build_receipt({"id": "x", "steps": []}, TRACE, "Anubhav Verma")

    def test_fingerprint_changes_when_plan_edited(self):
        edited = copy.deepcopy(PLAN)
        edited["steps"][2]["id"] = "send_to_everyone"
        self.assertNotEqual(fingerprint(PLAN, TRACE), fingerprint(edited, TRACE))

    def test_fingerprint_stable_for_same_inputs(self):
        self.assertEqual(fingerprint(PLAN, TRACE),
                         fingerprint(copy.deepcopy(PLAN), copy.deepcopy(TRACE)))

    def test_is_expired_before_and_after_ttl(self):
        r = self.receipt(ttl_hours=1)
        start = datetime.fromisoformat(r["approved_at"])
        self.assertFalse(is_expired(r, start + timedelta(minutes=30)))
        self.assertTrue(is_expired(r, start + timedelta(hours=2)))

    def test_render_text_shows_scope_and_fingerprint(self):
        text = render_text(self.receipt())
        self.assertIn("CONSENT RECEIPT", text)
        self.assertIn("send_email", text)
        self.assertIn("sha256:", text)
        self.assertEqual(step_label({"irreversible": True}), "IRREVERSIBLE")


if __name__ == "__main__":
    unittest.main()

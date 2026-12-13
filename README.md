# plan-consent-receipt

Issue a human-readable **consent receipt** for an approved agent plan:
who approved what, the exact scope they agreed to, when that consent
expires, which steps are irreversible, and a SHA-256 fingerprint that
binds the receipt to the plan and its approval trace.

Part of a daily micro-repo series exploring trustworthy, explainable,
human-in-the-loop agentic AI (BITS–RMIT project BRJP26100123:
*Building Trustworthy AI Systems through Explainability and
Human-in-the-Loop Control*).

## Why a receipt?

An approval click disappears into a log. A receipt is the artefact the
human can keep: it states the scope in plain words, names the
irreversible steps separately (so consent to them is explicit, not
implied), carries an expiry so stale consent cannot be reused, and is
fingerprinted so any later edit to the plan or trace is detectable.

## Usage

```bash
python3 plan_consent_receipt.py examples/plan.json examples/trace.jsonl \
    --approver "Anubhav Verma" --ttl-hours 24
```

```
CONSENT RECEIPT
===============
Plan:      email-weekly-summary (3 steps)
Approver:  Anubhav Verma
Approved:  2026-12-13T09:05:00+05:30
Expires:   2026-12-14T09:05:00+05:30 (24h)
Scope:
  1. read_inbox   — read-only
  2. draft_reply  — reversible
  3. send_email   — IRREVERSIBLE
Irreversible steps consented to: send_email
Fingerprint: sha256:...
```

## Rules

- A receipt is only issued if the trace contains an `approved` event;
  a rejected or never-reviewed plan raises `ConsentError`.
- Consent expires: `is_expired(receipt, now)` is true once the TTL
  passes, so an old receipt cannot authorise a new run.
- The fingerprint covers the canonical plan + approval events, so
  changing any step after approval changes the fingerprint.

## Tests

```bash
python3 -m pytest tests/ -q   # or: python3 -m unittest discover tests
```

Standard library only.

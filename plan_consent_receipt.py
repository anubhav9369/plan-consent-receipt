#!/usr/bin/env python3
"""Issue a human-readable consent receipt for an approved agent plan.

The receipt records who approved what, the exact scope consented to,
when consent expires, which steps are irreversible, and a SHA-256
fingerprint binding the receipt to the plan and its approval trace.

Standard library only.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone


class ConsentError(ValueError):
    """Raised when no valid approval exists to receipt."""


def load_trace(path):
    """Read a JSONL approval trace into a list of event dicts."""
    events = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def approval_event(events):
    """Return the last 'approved' event, or raise if there is none.

    A later 'rejected' event voids an earlier approval.
    """
    approved = None
    for event in events:
        kind = event.get("kind") or event.get("event")
        if kind == "approved":
            approved = event
        elif kind == "rejected":
            approved = None
    if approved is None:
        raise ConsentError("no standing approval in trace; cannot issue receipt")
    return approved


def step_label(step):
    if step.get("irreversible"):
        return "IRREVERSIBLE"
    if step.get("read_only"):
        return "read-only"
    return "reversible"


def fingerprint(plan, events):
    """SHA-256 over the canonical plan + approval-relevant events."""
    relevant = [e for e in events
                if (e.get("kind") or e.get("event")) in ("approved", "rejected")]
    canonical = json.dumps({"plan": plan, "events": relevant},
                           sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def build_receipt(plan, events, approver, ttl_hours=24):
    """Build a consent receipt dict from a plan and its trace."""
    approved = approval_event(events)
    steps = plan.get("steps", [])
    if not steps:
        raise ConsentError("plan has no steps; nothing to consent to")
    approved_at = approved.get("ts") or approved.get("timestamp")
    if approved_at:
        start = datetime.fromisoformat(approved_at.replace("Z", "+00:00"))
    else:
        start = datetime.now(timezone.utc)
    expires = start + timedelta(hours=ttl_hours)
    return {
        "plan_id": plan.get("id", "unnamed-plan"),
        "approver": approver,
        "approved_at": start.isoformat(),
        "expires_at": expires.isoformat(),
        "ttl_hours": ttl_hours,
        "scope": [{"step": s.get("id", f"step-{i + 1}"),
                   "label": step_label(s)} for i, s in enumerate(steps)],
        "irreversible_steps": [s.get("id", f"step-{i + 1}")
                               for i, s in enumerate(steps)
                               if s.get("irreversible")],
        "fingerprint": fingerprint(plan, events),
    }


def is_expired(receipt, now=None):
    """True once the receipt's consent window has passed."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    expires = datetime.fromisoformat(receipt["expires_at"])
    return now >= expires


def render_text(receipt):
    lines = [
        "CONSENT RECEIPT",
        "===============",
        f"Plan:      {receipt['plan_id']} ({len(receipt['scope'])} steps)",
        f"Approver:  {receipt['approver']}",
        f"Approved:  {receipt['approved_at']}",
        f"Expires:   {receipt['expires_at']} ({receipt['ttl_hours']}h)",
        "Scope:",
    ]
    for i, item in enumerate(receipt["scope"], 1):
        lines.append(f"  {i}. {item['step']:<14} — {item['label']}")
    irreversible = ", ".join(receipt["irreversible_steps"]) or "none"
    lines.append(f"Irreversible steps consented to: {irreversible}")
    lines.append(f"Fingerprint: {receipt['fingerprint']}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", help="plan JSON file")
    parser.add_argument("trace", help="approval trace JSONL file")
    parser.add_argument("--approver", required=True)
    parser.add_argument("--ttl-hours", type=float, default=24)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)
    with open(args.plan, encoding="utf-8") as fh:
        plan = json.load(fh)
    try:
        receipt = build_receipt(plan, load_trace(args.trace),
                                args.approver, args.ttl_hours)
    except ConsentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(receipt, indent=2) if args.json else render_text(receipt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

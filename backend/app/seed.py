"""
Starter data: templates for new workflow types, three example workflow types,
and some queue items. Runs once, when the database is empty.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config_schema import dump, validate_config
from .models import WorkflowItem, WorkflowTemplate, WorkflowType

PENDING = [{"path": "item.status", "op": "eq", "value": "pending"}]

# --------------------------------------------------------------------------- #
# Templates ("New type" -> start from ...). key/name are replaced on creation.
# --------------------------------------------------------------------------- #
TEMPLATES = [
    {
        "id": "blank", "name": "Blank", "description": "Two statuses and one action. Add widgets yourself.",
        "config": {
            "key": "template", "name": "New workflow", "layout": {"variant": "grid"},
            "statuses": ["open", "done"], "widgets": [],
            "actions": [{"id": "complete", "label": "Mark done", "transition_to": "done", "allowed_statuses": ["open"]}],
        },
    },
    {
        "id": "approval", "name": "Approval", "description": "Someone requests, someone approves or rejects with a comment.",
        "config": {
            "key": "template", "name": "Approval", "layout": {"variant": "grid"},
            "statuses": ["pending", "approved", "rejected"],
            "widgets": [
                {"type": "status", "id": "status", "title": "Status", "bind": "item.status", "span": {"xs": 12, "md": 4},
                 "styles": [{"value": "pending", "label": "Pending", "color": "warning"},
                            {"value": "approved", "label": "Approved", "color": "success"},
                            {"value": "rejected", "label": "Rejected", "color": "error"}],
                 "message_bind": "data.decision.comment"},
                {"type": "info", "id": "details", "title": "Request", "span": {"xs": 12, "md": 8},
                 "fields": [{"label": "Requested by", "bind": "data.requester"},
                            {"label": "Submitted", "bind": "item.created_at", "format": "datetime"},
                            {"label": "Reason", "bind": "data.reason"}]},
                {"type": "form", "id": "decision", "title": "Decision", "bind": "data.decision",
                 "fields": [{"name": "comment", "label": "Comment", "kind": "textarea"}],
                 "submit_action": "approve", "visible_when": PENDING},
                {"type": "actions", "id": "reject_row", "actions": ["reject"], "align": "left", "visible_when": PENDING},
            ],
            "actions": [
                {"id": "approve", "label": "Approve", "color": "success", "transition_to": "approved", "allowed_statuses": ["pending"]},
                {"id": "reject", "label": "Reject", "color": "error", "variant": "outlined", "transition_to": "rejected",
                 "allowed_statuses": ["pending"], "confirm": "Reject this request?"},
            ],
        },
    },
    {
        "id": "review", "name": "Document review", "description": "Edit a markdown document, request changes or approve.",
        "config": {
            "key": "template", "name": "Document review", "layout": {"variant": "card"},
            "statuses": ["in_review", "changes_requested", "approved"],
            "widgets": [
                {"type": "status", "id": "state", "title": "Review state", "bind": "item.status",
                 "styles": [{"value": "in_review", "label": "In review", "color": "info"},
                            {"value": "changes_requested", "label": "Changes requested", "color": "warning"},
                            {"value": "approved", "label": "Approved", "color": "success"}]},
                {"type": "markdown", "id": "body", "title": "Document", "bind": "data.body",
                 "editable": True, "save_action": "save"},
                {"type": "form", "id": "feedback", "title": "Feedback", "bind": "data.review",
                 "fields": [{"name": "comment", "label": "What needs to change?", "kind": "textarea", "required": True}],
                 "submit_action": "request_changes",
                 "visible_when": [{"path": "item.status", "op": "eq", "value": "in_review"}]},
                {"type": "actions", "id": "approve_row", "actions": ["approve"],
                 "visible_when": [{"path": "item.status", "op": "eq", "value": "in_review"}]},
            ],
            "actions": [
                {"id": "save", "label": "Save", "variant": "outlined", "allowed_statuses": ["in_review", "changes_requested"]},
                {"id": "request_changes", "label": "Request changes", "color": "warning",
                 "transition_to": "changes_requested", "allowed_statuses": ["in_review"]},
                {"id": "approve", "label": "Approve", "color": "success", "transition_to": "approved",
                 "allowed_statuses": ["in_review"]},
            ],
        },
    },
    {
        "id": "status_tracker", "name": "Status tracker", "description": "A process that moves through steps, with counters and a retry.",
        "config": {
            "key": "template", "name": "Status tracker", "layout": {"variant": "grid"},
            "statuses": ["queued", "running", "succeeded", "failed"],
            "widgets": [
                {"type": "status", "id": "progress", "title": "Progress", "bind": "item.status",
                 "styles": [{"value": "queued", "label": "Queued"},
                            {"value": "running", "label": "Running", "color": "info"},
                            {"value": "succeeded", "label": "Succeeded", "color": "success"},
                            {"value": "failed", "label": "Failed", "color": "error"}],
                 "steps": ["queued", "running", "succeeded"], "message_bind": "data.message"},
                {"type": "stats", "id": "numbers", "title": "Numbers",
                 "items": [{"label": "Processed", "bind": "data.processed", "color": "success"},
                           {"label": "Errors", "bind": "data.errors", "color": "error"}]},
                {"type": "actions", "id": "retry_row", "actions": ["retry"],
                 "visible_when": [{"path": "item.status", "op": "eq", "value": "failed"}]},
            ],
            "actions": [{"id": "retry", "label": "Retry", "transition_to": "queued", "allowed_statuses": ["failed"]}],
        },
    },
]

# --------------------------------------------------------------------------- #
# Example workflow types
# --------------------------------------------------------------------------- #
ACCESS_REQUEST = {
    "key": "access_request", "name": "Access request",
    "description": "Grant people access to internal systems",
    "layout": {"variant": "grid"},
    "statuses": ["pending", "approved", "rejected"],
    "data_sources": ["access_counts", "requester_profile"],
    "widgets": [
        {"type": "stats", "id": "counts", "title": "This system",
         "items": [{"label": "Open requests", "bind": "sources.access_counts.open", "color": "warning"},
                   {"label": "Approved (30 days)", "bind": "sources.access_counts.approved_30d", "color": "success"},
                   {"label": "Current members", "bind": "sources.access_counts.members", "color": "primary"}]},
        {"type": "alert", "id": "risk", "severity": "warning", "bind": "data.risk_note",
         "visible_when": [{"path": "data.risk_note", "op": "exists"}]},
        {"type": "info", "id": "request", "title": "Request", "span": {"xs": 12, "md": 7},
         "fields": [{"label": "Requester", "bind": "data.requester"},
                    {"label": "System", "bind": "data.system", "format": "chip"},
                    {"label": "Requested role", "bind": "data.requested_role", "format": "chip"},
                    {"label": "Reason", "bind": "data.reason"}]},
        {"type": "info", "id": "profile", "title": "Requester profile", "span": {"xs": 12, "md": 5}, "columns": 1,
         "fields": [{"label": "Department", "bind": "sources.requester_profile.department"},
                    {"label": "Manager", "bind": "sources.requester_profile.manager"},
                    {"label": "Location", "bind": "sources.requester_profile.location"}]},
        {"type": "status", "id": "outcome", "title": "Outcome", "bind": "item.status",
         "styles": [{"value": "pending", "label": "Pending", "color": "warning"},
                    {"value": "approved", "label": "Approved", "color": "success"},
                    {"value": "rejected", "label": "Rejected", "color": "error"}],
         "message_bind": "data.decision.note",
         "visible_when": [{"path": "item.status", "op": "neq", "value": "pending"}]},
        {"type": "form", "id": "decision", "title": "Grant access", "bind": "data.decision",
         "fields": [{"name": "access_level", "label": "Access level", "kind": "select", "required": True,
                     "options": ["read", "write", "admin"]},
                    {"name": "expires_on", "label": "Expires on", "kind": "date",
                     "help_text": "Leave empty for permanent access"},
                    {"name": "note", "label": "Note to requester", "kind": "textarea", "max_length": 500},
                    {"name": "notify_manager", "label": "Notify their manager", "kind": "checkbox"}],
         "submit_action": "approve", "visible_when": PENDING},
        {"type": "actions", "id": "reject_row", "actions": ["reject"], "align": "left", "visible_when": PENDING},
    ],
    "actions": [
        {"id": "approve", "label": "Approve", "color": "success", "transition_to": "approved", "allowed_statuses": ["pending"]},
        {"id": "reject", "label": "Reject request", "color": "error", "variant": "text", "transition_to": "rejected",
         "allowed_statuses": ["pending"], "confirm": "Reject this access request?"},
    ],
}

ARTICLE = """# Rotating API keys

API keys should be rotated **every 90 days** or immediately after a suspected leak.

## Steps
1. Create the new key in *Settings → API keys*.
2. Deploy it to every service that uses the old key.
3. Watch error rates for 24 hours.
4. Revoke the old key.

> Never paste keys into tickets or chat.
"""

CONTENT_REVIEW = {
    **TEMPLATES[2]["config"],
    "key": "content_review", "name": "Content review", "description": "Review knowledge-base articles",
    "data_sources": ["requester_profile"],
}
CONTENT_REVIEW["widgets"] = [
    {**CONTENT_REVIEW["widgets"][0], "span": {"xs": 12, "md": 5}, "message_bind": "data.review.comment"},
    {"type": "info", "id": "meta", "title": "Details", "span": {"xs": 12, "md": 7}, "columns": 3,
     "fields": [{"label": "Author", "bind": "data.author"},
                {"label": "Team", "bind": "sources.requester_profile.department"},
                {"label": "Submitted", "bind": "item.created_at", "format": "datetime"}]},
    *CONTENT_REVIEW["widgets"][1:],
]

DEPLOYMENT = {
    "key": "deployment", "name": "Deployment", "description": "Release pipeline runs",
    "layout": {"variant": "grid"},
    "statuses": ["queued", "running", "succeeded", "failed", "rolled_back"],
    "widgets": [
        {"type": "status", "id": "pipeline", "title": "Pipeline", "bind": "item.status",
         "styles": [{"value": "queued", "label": "Queued"},
                    {"value": "running", "label": "Running", "color": "info"},
                    {"value": "succeeded", "label": "Succeeded", "color": "success"},
                    {"value": "failed", "label": "Failed", "color": "error"},
                    {"value": "rolled_back", "label": "Rolled back", "color": "warning"}],
         "steps": ["queued", "running", "succeeded"], "message_bind": "data.message"},
        {"type": "stats", "id": "tests", "title": "Test results",
         "items": [{"label": "Passed", "bind": "data.tests.passed", "color": "success"},
                   {"label": "Failed", "bind": "data.tests.failed", "color": "error"},
                   {"label": "Skipped", "bind": "data.tests.skipped"},
                   {"label": "Coverage", "bind": "data.tests.coverage", "format": "percent"}]},
        {"type": "info", "id": "release", "title": "Release", "columns": 3,
         "fields": [{"label": "Environment", "bind": "data.environment", "format": "chip"},
                    {"label": "Version", "bind": "data.version"},
                    {"label": "Commit", "bind": "data.commit"},
                    {"label": "Requested by", "bind": "item.assignee"},
                    {"label": "Started", "bind": "data.started_at", "format": "datetime"}]},
        {"type": "actions", "id": "failed_actions", "actions": ["retry"],
         "visible_when": [{"path": "item.status", "op": "eq", "value": "failed"}]},
        {"type": "actions", "id": "success_actions", "actions": ["rollback"],
         "visible_when": [{"path": "item.status", "op": "eq", "value": "succeeded"}]},
    ],
    "actions": [
        {"id": "retry", "label": "Retry deployment", "transition_to": "queued", "allowed_statuses": ["failed"]},
        {"id": "rollback", "label": "Roll back", "color": "error", "variant": "outlined", "transition_to": "rolled_back",
         "allowed_statuses": ["succeeded"], "confirm": "Roll production back to the previous version?"},
    ],
}

ITEMS = [
    ("access_request", "Maria Lopez → Snowflake (analyst)", "pending", "you", 2,
     {"requester": "Maria Lopez", "system": "Snowflake", "requested_role": "analyst",
      "reason": "Quarter-end revenue reporting", "risk_note": "This role can read payroll tables."}),
    ("access_request", "Ken Ito → Snowflake (admin)", "pending", "you", 5,
     {"requester": "Ken Ito", "system": "Snowflake", "requested_role": "admin", "reason": "Warehouse tuning"}),
    ("access_request", "Tom Becker → GitHub (admin)", "rejected", "you", 50,
     {"requester": "Tom Becker", "system": "GitHub", "requested_role": "admin", "reason": "Manage repos"}),
    ("content_review", "Rotating API keys", "in_review", "you", 20,
     {"author": "Priya Shah", "body": ARTICLE}),
    ("content_review", "Onboarding checklist", "changes_requested", "you", 70,
     {"author": "Tom Becker", "body": "# Onboarding\n\n- [ ] Laptop\n- [ ] Accounts\n",
      "review": {"comment": "Please add the security training step."}}),
    ("deployment", "billing-api 4.12.0 → prod", "failed", "dana", 1,
     {"environment": "production", "version": "4.12.0", "commit": "9f3c2ab", "started_at": "2026-12-01T21:10:00+00:00",
      "message": "Smoke test 'charge-refund' failed after 3 attempts",
      "tests": {"passed": 412, "failed": 3, "skipped": 7, "coverage": 0.874}}),
    ("deployment", "search-web 2.3.1 → prod", "succeeded", "sam", 4,
     {"environment": "production", "version": "2.3.1", "commit": "1ab77e0", "started_at": "2026-12-01T18:00:00+00:00",
      "message": "Healthy for 2h", "tests": {"passed": 230, "failed": 0, "skipped": 2, "coverage": 0.91}}),
]


def seed(db: Session) -> None:
    if db.execute(select(WorkflowType)).first():
        return
    for t in TEMPLATES:
        cfg, errors = validate_config(t["config"])
        assert cfg, (t["id"], errors)
        db.add(WorkflowTemplate(id=t["id"], name=t["name"], description=t["description"], config=dump(cfg)))
    for raw in (ACCESS_REQUEST, CONTENT_REVIEW, DEPLOYMENT):
        cfg, errors = validate_config(raw)
        assert cfg, (raw["key"], errors)
        db.add(WorkflowType(key=cfg.key, name=cfg.name, config=dump(cfg), updated_by="seed"))
    now = datetime.now(timezone.utc)
    for n, (wt, title, status, assignee, hours_ago, data) in enumerate(ITEMS, start=1001):
        at = now - timedelta(hours=hours_ago)
        db.add(WorkflowItem(id=f"WF-{n}", workflow_type=wt, title=title, status=status, assignee=assignee,
                            data=data, created_at=at, updated_at=at))
    db.commit()

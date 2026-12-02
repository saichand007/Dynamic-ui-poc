import copy
import json
import pathlib

from app.catalog import WIDGET_MODELS
from app.seed import ACCESS_REQUEST
from tests.conftest import FakeLLM


def view(client, item_id):
    return client.get(f"/api/items/{item_id}/view").json()


# ---------------- catalog & templates ----------------

def test_catalog_lists_every_widget_with_schema_and_example(client):
    cat = client.get("/api/catalog").json()
    assert {w["type"] for w in cat["widgets"]} == set(WIDGET_MODELS)
    form = next(w for w in cat["widgets"] if w["type"] == "form")
    assert form["schema"]["properties"]["submit_action"]["x-editor"] == "action"
    assert {d["name"] for d in cat["data_sources"]} >= {"access_counts", "requester_profile"}


def test_every_template_creates_a_valid_type(client):
    for t in client.get("/api/templates").json():
        cfg = client.get(f"/api/templates/{t['id']}").json()["config"]
        cfg.update(key=f"from_{t['id']}", name=f"From {t['name']}")
        r = client.post("/api/workflow-types", json={"config": cfg})
        assert r.status_code == 201, r.json()
    assert client.post("/api/workflow-types", json={"config": cfg}).status_code == 409


def test_frontend_contract_file_is_up_to_date():
    path = pathlib.Path(__file__).resolve().parents[2] / "frontend/src/generated/widget-types.json"
    assert json.loads(path.read_text()) == sorted(WIDGET_MODELS), "run scripts/export_widget_types.py"


# ---------------- editing in place ----------------

def test_update_in_place_with_revision_check(client):
    t = client.get("/api/workflow-types/deployment").json()
    cfg = t["config"]
    cfg["widgets"][1]["title"] = "Automated tests"
    r = client.put("/api/workflow-types/deployment", json={"config": cfg, "revision": t["revision"]})
    assert r.status_code == 200 and r.json()["revision"] == t["revision"] + 1
    stale = client.put("/api/workflow-types/deployment", json={"config": cfg, "revision": t["revision"]})
    assert stale.status_code == 409
    assert view(client, "WF-1006")["config"]["widgets"][1]["title"] == "Automated tests"  # live immediately


def test_validation_catches_bad_configs(client):
    bad = copy.deepcopy(ACCESS_REQUEST)
    bad["widgets"].append({"type": "chart", "id": "c"})
    assert not client.post("/api/workflow-types/validate", json={"config": bad}).json()["valid"]

    bad = copy.deepcopy(ACCESS_REQUEST)
    bad["data_sources"] = ["requester_profile"]  # widgets still use sources.access_counts.*
    errs = client.post("/api/workflow-types/validate", json={"config": bad}).json()["errors"]
    assert any("needs data source 'access_counts'" in e["msg"] for e in errs)

    bad = copy.deepcopy(ACCESS_REQUEST)
    bad["data_sources"].append("payroll_db")
    errs = client.post("/api/workflow-types/validate", json={"config": bad}).json()["errors"]
    assert any(e["msg"] == "unknown data source 'payroll_db'" for e in errs)


# ---------------- view & actions ----------------

def test_view_includes_data_source_values(client):
    v = view(client, "WF-1001")
    assert v["sources"]["access_counts"]["open"] == 2          # two pending Snowflake requests
    assert v["sources"]["requester_profile"]["manager"] == "Ken Ito"


def test_form_action_validates_saves_and_audits(client):
    url = "/api/items/WF-1001/actions/approve"
    r = client.post(url, json={"source_widget": "decision", "values": {"access_level": ""}})
    assert r.status_code == 422
    assert r.json()["detail"]["errors"][0] == {"loc": ["access_level"], "msg": "Required"}

    r = client.post(url, json={"source_widget": "decision",
                               "values": {"access_level": "write", "expires_on": "2027-03-31", "note": "ok"}})
    assert r.status_code == 200
    v = r.json()
    assert v["item"]["status"] == "approved"
    assert v["data"]["decision"]["access_level"] == "write"
    assert view(client, "WF-1002")["sources"]["access_counts"]["open"] == 1   # sources are live
    events = client.get("/api/items/WF-1001/events").json()
    assert events[-1]["action"] == "approve" and events[-1]["values"]["access_level"] == "write"
    # The form is now hidden and the action not allowed: the server refuses
    assert client.post(url, json={"source_widget": "decision", "values": {"access_level": "read"}}).status_code == 409


def test_preview_action_does_not_save(client):
    cfg = client.get("/api/workflow-types/content_review").json()["config"]
    sample = view(client, "WF-1004")
    body = {"config": cfg, "sample": sample, "action_id": "request_changes",
            "source_widget": "feedback", "values": {"comment": "Add an example"}}
    r = client.post("/api/preview/action", json=body).json()
    assert r["sample"]["item"]["status"] == "changes_requested"
    assert view(client, "WF-1004")["item"]["status"] == "in_review"


# ---------------- AI ----------------

def test_ai_disabled_without_a_key(client):
    assert client.get("/api/ai/status").json()["enabled"] is False
    r = client.post("/api/ai/generate", json={"description": "expense claims", "key": "exp", "name": "Exp"})
    assert r.status_code == 503


def test_ai_generate_fixes_its_own_mistakes(client, use_llm):
    good = {"key": "expense_claim", "name": "Expense claim", "statuses": ["submitted", "paid"],
            "widgets": [{"type": "form", "id": "claim", "bind": "data.claim", "submit_action": "pay",
                         "fields": [{"name": "amount", "label": "Amount", "kind": "number", "required": True}]}],
            "actions": [{"id": "pay", "label": "Pay", "transition_to": "paid"}]}
    bad = {**good, "widgets": [{"type": "chart", "id": "c"}]}          # not in the catalog
    llm = use_llm(FakeLLM(bad, good))
    r = client.post("/api/ai/generate", json={"description": "Expense claims paid by finance",
                                              "key": "expense_claim", "name": "Expense claim",
                                              "template_id": "approval"}).json()
    assert r["attempts"] == 2 and r["config"]["key"] == "expense_claim"
    first, second = llm.calls
    assert "### form (Input form)" in first["system"]                  # catalog is in the prompt
    assert "access_counts" in first["system"]                          # data sources too
    assert "template to start from" in first["messages"][0]["content"]
    assert "problems" in second["messages"][-1]["content"]             # errors were fed back
    assert client.get("/api/workflow-types/expense_claim").status_code == 404  # not saved


def test_ai_edit_keeps_the_key(client, use_llm):
    cfg = client.get("/api/workflow-types/deployment").json()["config"]
    renamed = {**cfg, "key": "other"}
    changed = copy.deepcopy(cfg)
    changed["widgets"][0]["title"] = "Pipeline status"
    use_llm(FakeLLM(renamed, changed))
    r = client.post("/api/ai/edit", json={"config": cfg, "instruction": "rename the first widget"}).json()
    assert r["attempts"] == 2 and r["config"]["widgets"][0]["title"] == "Pipeline status"

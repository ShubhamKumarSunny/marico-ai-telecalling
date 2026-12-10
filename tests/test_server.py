"""HTTP API checks that need no model: the demo reset archives instead of deleting."""
import json

from fastapi.testclient import TestClient

from app import server
from app import session as session_mod
from app.data import get_store


def test_reset_archives_calls_and_zeroes_counters(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "CALLS", {})
    (tmp_path / "calls").mkdir()
    (tmp_path / "orders").mkdir()
    call = {"call_id": "CALL-X", "retailer_id": "R023", "retailer_name": "Patel Agency", "outcome": "order_placed",
            "order_status": "confirmed", "summary": "", "started_at": "", "order": {"order_value_inr": 1936},
            "events": []}
    (tmp_path / "calls" / "CALL-X.json").write_text(json.dumps(call))
    (tmp_path / "orders" / "ORD-X.json").write_text("{}")
    c = TestClient(server.app)
    assert c.get("/api/outputs").json()["kpis"]["calls"] == 1

    r = c.post("/api/reset").json()
    assert r["archived_calls"] == 1
    assert c.get("/api/outputs").json()["kpis"]["calls"] == 0
    archived = list((tmp_path / "archive").glob("*/calls/CALL-X.json")) + list((tmp_path / "archive").glob("*/orders/ORD-X.json"))
    assert len(archived) == 2      # moved, not deleted


def test_reset_refuses_during_a_call(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path)
    s = session_mod.CallSession(get_store(), "R023")
    monkeypatch.setattr(server, "CALLS", {"CALL-LIVE": (s, None)})
    assert TestClient(server.app).post("/api/reset").status_code == 409


def _phone_client(tmp_path, monkeypatch):
    monkeypatch.setattr(session_mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(server, "CALLS", {})
    monkeypatch.setattr(server, "PHONE", {"ringing": None})
    monkeypatch.setattr(server, "PHONE_STATUS", {})
    return TestClient(server.app)


def test_phone_rings_and_is_answered(tmp_path, monkeypatch):
    c = _phone_client(tmp_path, monkeypatch)
    assert c.get("/api/phone/ring").json() == {"ring": None}
    d = c.post("/api/phone/ring", json={"retailer_id": "R023", "clock": "12:30"}).json()
    assert d["mode"] == "live" and d["phone"] == "ringing"
    ring = c.get("/api/phone/ring").json()["ring"]
    assert ring["call_id"] == d["call_id"] and ring["retailer"] == "Patel Agency"
    assert c.post(f"/api/phone/{d['call_id']}/answer").json()["phone"] == "answered"
    assert c.get("/api/phone/ring").json() == {"ring": None}           # no longer ringing
    assert c.post(f"/api/phone/{d['call_id']}/answer").status_code == 409
    call = c.get(f"/api/calls/{d['call_id']}").json()
    assert call["phone"] == "answered" and not call["ended"]
    assert c.get("/phone").status_code == 200


def test_declined_or_cancelled_ring_saves_nothing(tmp_path, monkeypatch):
    c = _phone_client(tmp_path, monkeypatch)
    a = c.post("/api/phone/ring", json={"retailer_id": "R023"}).json()["call_id"]
    assert c.post("/api/reset").status_code == 409                     # a ringing call is a call in progress
    assert c.post(f"/api/phone/{a}/decline").json()["phone"] == "declined"
    b = c.post("/api/phone/ring", json={"retailer_id": "R023"}).json()["call_id"]
    assert c.post(f"/api/calls/{b}/hangup").json()["ended"]           # console gave up while it rang
    assert c.get(f"/api/calls/{b}").json()["phone"] == "cancelled"
    assert not list(tmp_path.glob("calls/*.json"))                     # nothing was said, nothing recorded
    assert c.post("/api/reset").status_code == 200


def test_new_ring_replaces_an_unanswered_one_and_dnc_never_rings(tmp_path, monkeypatch):
    c = _phone_client(tmp_path, monkeypatch)
    a = c.post("/api/phone/ring", json={"retailer_id": "R023"}).json()["call_id"]
    b = c.post("/api/phone/ring", json={"retailer_id": "R002"}).json()["call_id"]
    assert c.get(f"/api/calls/{a}").json()["phone"] == "cancelled"
    assert c.get("/api/phone/ring").json()["ring"]["call_id"] == b
    assert c.post("/api/phone/ring", json={"retailer_id": "R001"}).status_code == 403
    assert c.post(f"/api/phone/{b}/ring").status_code == 400

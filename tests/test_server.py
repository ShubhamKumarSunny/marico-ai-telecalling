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

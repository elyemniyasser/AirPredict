"""Alertes SMS : un faux serveur HTTP remplace Infobip, aucun vrai SMS n'est envoyé."""
import json
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from app import alerts
from app.main import app, sample_forecast

PHONE = "+212612345678"


@pytest.fixture
def infobip(monkeypatch, tmp_path):
    received = []

    class Handler(BaseHTTPRequestHandler):
        status = 200
        group = "PENDING"

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers["Authorization"], body["messages"][0]))
            self.send_response(Handler.status)
            self.end_headers()
            self.wfile.write(json.dumps({"messages": [
                {"status": {"groupName": Handler.group, "name": "X"}}]}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(alerts, "DB_PATH", tmp_path / "alerts.db")
    monkeypatch.setattr(alerts, "BASE_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(alerts, "API_KEY", "k")
    yield received, Handler
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(infobip, monkeypatch):
    # L'envoi au démarrage est coupé ici : il a son propre test.
    with monkeypatch.context() as m:
        m.setattr(alerts, "is_configured", lambda: False)
        c = TestClient(app)
        c.__enter__()
    yield c
    c.__exit__(None, None, None)


def test_startup_notifies_subscribers(infobip):
    received, _ = infobip
    alerts.subscribe(PHONE, {"air_quality": "Bon"})
    with TestClient(app):
        deadline = time.monotonic() + 10
        while not received and time.monotonic() < deadline:
            time.sleep(0.05)
    assert [sms["destinations"] for _, _, sms in received] == [[{"to": PHONE[1:]}]]


def test_bad_air_sends_one_sms_per_forecast(client, infobip):
    received, _ = infobip
    r = client.post("/alerts", json={"phone": "+212 6 12-34-56-78"})
    assert r.status_code == 200 and r.json() == {"sms": "sent", "air_quality": "Mauvais"}
    assert client.post("/alerts", json={"phone": PHONE}).json()["sms"] == "already_sent"
    alerts.notify_all(sample_forecast())
    assert len(received) == 1
    path, auth, sms = received[0]
    assert path == "/sms/3/messages" and auth == "App k"
    assert sms["sender"] == "InfoSMS" and sms["destinations"] == [{"to": PHONE[1:]}]
    text = sms["content"]["text"]
    assert "mauvais" in text and "05/04/2005 à 14h" in text and len(text) <= 160


def test_new_forecast_notifies_subscribers_automatically(client, infobip):
    received, _ = infobip
    good = {**sample_forecast(), "air_quality": "Bon"}
    assert alerts.subscribe(PHONE, good) == "not_needed"
    assert received == []
    alerts.notify_all(sample_forecast())
    assert len(received) == 1


def test_unsubscribe(client, infobip):
    received, _ = infobip
    alerts.subscribe(PHONE, {**sample_forecast(), "air_quality": "Bon"})
    assert client.post("/alerts/unsubscribe", json={"phone": PHONE}).status_code == 204
    alerts.notify_all(sample_forecast())
    assert received == []


@pytest.mark.parametrize("phone", ["0612345678", "+33612345678", "+21261234567", "+212612345678x", ""])
def test_invalid_phone(client, infobip, phone):
    r = client.post("/alerts", json={"phone": phone})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert infobip[0] == []


@pytest.mark.parametrize("status, group", [(401, "PENDING"), (200, "REJECTED")])
def test_refusal_then_retry(client, infobip, status, group):
    infobip[1].status, infobip[1].group = status, group
    assert client.post("/alerts", json={"phone": PHONE}).status_code == 502
    infobip[1].status, infobip[1].group = 200, "PENDING"
    assert client.post("/alerts", json={"phone": PHONE}).json()["sms"] == "sent"


def test_daily_limit(client, infobip, monkeypatch):
    monkeypatch.setattr(alerts, "DAILY_LIMIT", 1)
    client.post("/alerts", json={"phone": PHONE})
    assert client.post("/alerts", json={"phone": "+212712345678"}).status_code == 429


def test_not_configured(client, monkeypatch):
    monkeypatch.setattr(alerts, "API_KEY", "")
    assert client.post("/alerts", json={"phone": PHONE}).status_code == 501


def test_sensitive_profile_is_alerted_earlier(client, infobip):
    received, _ = infobip
    medium = {**sample_forecast(), "air_quality": "Moyen"}
    assert alerts.subscribe(PHONE, medium) == "not_needed"
    assert alerts.subscribe(PHONE, medium, "asthmatique") == "sent"
    assert len(received) == 1
    assert client.post("/alerts", json={"phone": PHONE, "profile": "x"}).status_code == 422


def test_old_database_keeps_its_subscribers(client, infobip):
    db = sqlite3.connect(alerts.DB_PATH)
    db.execute("CREATE TABLE subscribers (phone TEXT PRIMARY KEY, last_forecast TEXT)")
    db.execute("INSERT INTO subscribers VALUES (?, NULL)", (PHONE,))
    db.commit()
    db.close()
    alerts.notify_all(sample_forecast())
    assert len(infobip[0]) == 1

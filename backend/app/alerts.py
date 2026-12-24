"""
alerts.py — Alertes SMS quand la qualité de l'air prévue est mauvaise.

Les SMS partent via l'API Infobip. Le compte d'essai gratuit n'écrit qu'aux numéros
vérifiés dans le portail Infobip, avec un nombre limité de SMS.
"""
import json
import os
import re
import sqlite3
import threading
import urllib.error
import urllib.request
from contextlib import closing
from datetime import date
from pathlib import Path

DB_PATH = Path(os.getenv("ALERTS_DB", Path(__file__).resolve().parents[1] / "data" / "alerts.db"))
BASE_URL = os.getenv("INFOBIP_BASE_URL", "")
API_KEY = os.getenv("INFOBIP_API_KEY", "")
SENDER = os.getenv("INFOBIP_SENDER") or "InfoSMS"  # expéditeur de test des comptes d'essai
# L'endpoint est public et les SMS gratuits sont comptés : mobiles marocains seulement et plafond quotidien.
ALLOWED_PREFIXES = tuple(os.getenv("SMS_ALLOWED_PREFIXES", "+2126,+2127").split(","))
DAILY_LIMIT = int(os.getenv("SMS_DAILY_LIMIT", "10"))

BAD_LABELS = {"Mauvais", "Très mauvais", "Extrêmement mauvais"}


def alert_labels(profile: str) -> set[str]:
    """Niveaux qui déclenchent un SMS : les profils plus exposés sont prévenus dès « Moyen »."""
    return BAD_LABELS if profile == "general" else BAD_LABELS | {"Moyen"}


_lock = threading.Lock()  # empêche deux requêtes simultanées d'envoyer le même SMS


class QuotaExceeded(Exception):
    pass


def is_configured() -> bool:
    return bool(BASE_URL and API_KEY)


def normalize_phone(raw: str) -> str:
    phone = re.sub(r"[\s.\-()]", "", raw)
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
        raise ValueError("Numéro invalide : utilisez le format international, par exemple +212 6 12 34 56 78.")
    if not phone.startswith(ALLOWED_PREFIXES):
        raise ValueError(f"Seuls les numéros commençant par {' ou '.join(ALLOWED_PREFIXES)} sont acceptés.")
    if phone.startswith("+212") and len(phone) != 13:
        raise ValueError("Numéro invalide : un mobile marocain a 9 chiffres après +212.")
    return phone


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("CREATE TABLE IF NOT EXISTS subscribers (phone TEXT PRIMARY KEY, last_forecast TEXT, "
               "profile TEXT NOT NULL DEFAULT 'general')")
    # Base créée avant l'ajout des profils : on garde les inscrits.
    if "profile" not in {column[1] for column in db.execute("PRAGMA table_info(subscribers)")}:
        db.execute("ALTER TABLE subscribers ADD COLUMN profile TEXT NOT NULL DEFAULT 'general'")
    db.execute("CREATE TABLE IF NOT EXISTS sends (day TEXT)")
    return db


def send_sms(phone: str, text: str) -> None:
    """Lève OSError si Infobip est injoignable ou refuse le message."""
    base = BASE_URL if "://" in BASE_URL else f"https://{BASE_URL}"  # le portail l'affiche sans https
    request = urllib.request.Request(
        f"{base.rstrip('/')}/sms/3/messages",
        data=json.dumps({"messages": [{
            "sender": SENDER, "destinations": [{"to": phone.lstrip("+")}], "content": {"text": text},
        }]}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "Authorization": f"App {API_KEY}", "User-Agent": "AirPredict"},
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            status = json.load(response)["messages"][0]["status"]
    except urllib.error.HTTPError as exc:
        raise OSError(f"HTTP {exc.code} {exc.read(500).decode(errors='replace')}") from exc
    # Un refus peut aussi arriver avec un code 200.
    if status["groupName"] in {"REJECTED", "UNDELIVERABLE"}:
        raise OSError(f"{status['name']} : {status.get('description')}")


def message(forecast: dict) -> str:
    # Uniquement des caractères de l'alphabet SMS (pas de ê ni µ) pour tenir dans un seul SMS.
    label = forecast["air_quality"].replace("ê", "e").lower()
    return (f"AirPredict : air {label} prévu le {forecast['forecast_timestamp']:%d/%m/%Y à %Hh}, "
            f"NO2 {forecast['predicted_value']:.0f} ug/m3. Données historiques, pas de temps réel.")


def _notify(db: sqlite3.Connection, phone: str, forecast: dict) -> str:
    """Au plus un SMS par numéro et par prévision."""
    last_forecast, profile = db.execute(
        "SELECT last_forecast, profile FROM subscribers WHERE phone = ?", (phone,)).fetchone()
    if forecast["air_quality"] not in alert_labels(profile):
        return "not_needed"
    key = forecast["forecast_timestamp"].isoformat()
    if last_forecast == key:
        return "already_sent"
    today = date.today().isoformat()
    if db.execute("SELECT COUNT(*) FROM sends WHERE day = ?", (today,)).fetchone()[0] >= DAILY_LIMIT:
        raise QuotaExceeded("Limite de SMS atteinte pour aujourd'hui. Réessayez demain.")
    send_sms(phone, message(forecast))
    db.execute("INSERT INTO sends VALUES (?)", (today,))
    db.execute("UPDATE subscribers SET last_forecast = ? WHERE phone = ?", (key, phone))
    db.commit()
    return "sent"


def subscribe(phone: str, forecast: dict, profile: str = "general") -> str:
    with _lock, closing(_connect()) as db:
        # Si l'envoi échoue, rien n'est validé : l'inscription est annulée avec lui.
        db.execute("INSERT INTO subscribers (phone, profile) VALUES (?, ?) "
                   "ON CONFLICT(phone) DO UPDATE SET profile = excluded.profile", (phone, profile))
        result = _notify(db, phone, forecast)
        db.commit()
        return result


def unsubscribe(phone: str) -> None:
    with _lock, closing(_connect()) as db:
        db.execute("DELETE FROM subscribers WHERE phone = ?", (phone,))
        db.commit()


def notify_all(forecast: dict) -> None:
    """Prévient les abonnés qui n'ont pas encore reçu cette prévision."""
    with _lock, closing(_connect()) as db:
        for (phone,) in db.execute("SELECT phone FROM subscribers").fetchall():
            try:
                _notify(db, phone, forecast)
            except (OSError, QuotaExceeded) as exc:
                print(f"[AirPredict] Alerte SMS non envoyée : {exc}")

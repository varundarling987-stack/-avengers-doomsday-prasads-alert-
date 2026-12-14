import hashlib
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
STATE_FILE = ROOT / "state.json"
BOOKING_URL = CONFIG["booking_url"]

def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"last_fingerprint": ""}

def get_authorized_availability():
    """
    Reads an availability JSON feed that you are authorized to access.
    Do not point this at undocumented/private BookMyShow APIs or scrape
    BookMyShow pages. Ask the provider/theatre for an approved feed or
    integration. Expected JSON format is documented in README.md.
    """
    feed_url = os.getenv("AVAILABILITY_FEED_URL", "").strip()
    if not feed_url:
        raise RuntimeError(
            "AVAILABILITY_FEED_URL is missing. Configure an authorized "
            "availability JSON feed; this project does not scrape BookMyShow."
        )

    response = requests.get(feed_url, timeout=20)
    response.raise_for_status()
    data = response.json()

    expected = {
        "movie": CONFIG["movie"],
        "theatre": CONFIG["theatre"],
        "date": CONFIG["date"],
    }
    for key, expected_value in expected.items():
        if str(data.get(key, "")).strip().casefold() != expected_value.casefold():
            raise ValueError(
                f"Feed {key!r} did not match configured value "
                f"{expected_value!r}. Check your feed mapping."
            )

    if not isinstance(data.get("shows", []), list):
        raise ValueError("Feed field 'shows' must be a list.")
    return data

def fingerprint(data):
    normalized = {
        "status": str(data.get("status", "")).lower(),
        "shows": sorted([
            {
                "time": str(show.get("time", "")),
                "booking_url": str(show.get("booking_url", BOOKING_URL)),
                "availability": str(show.get("availability", "available")).lower(),
            }
            for show in data.get("shows", [])
        ], key=lambda x: (x["time"], x["booking_url"]))
    }
    raw = json.dumps(normalized, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def is_open(data):
    status_open = str(data.get("status", "")).lower() in {
        "open", "available", "book tickets"
    }
    available_shows = [
        s for s in data.get("shows", [])
        if str(s.get("availability", "available")).lower()
        in {"available", "fast filling", "open"}
    ]
    return status_open or bool(available_shows)

def telegram_notify(message):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("Telegram secrets are missing.")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    r = requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=20)
    r.raise_for_status()

def whatsapp_notify(movie, theatre, date, show_summary, booking_url):
    """
    Uses an approved WhatsApp Business Cloud API template.
    Create/approve a template with four text variables:
    movie, theatre, date, show_summary. Set WA_TEMPLATE_NAME and WA_LANGUAGE.
    """
    token = os.getenv("WA_ACCESS_TOKEN", "").strip()
    phone_number_id = os.getenv("WA_PHONE_NUMBER_ID", "").strip()
    recipient = os.getenv("WA_TO", "").strip()
    template_name = os.getenv("WA_TEMPLATE_NAME", "movie_ticket_alert").strip()
    language = os.getenv("WA_LANGUAGE", "en_US").strip()
    graph_version = os.getenv("WA_GRAPH_VERSION", "v27.0").strip()

    if not all([token, phone_number_id, recipient]):
        raise RuntimeError("WhatsApp Cloud API secrets are missing.")

    url = f"https://graph.facebook.com/{graph_version}/{phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
            "components": [{
                "type": "body",
                "parameters": [
                    {"type": "text", "text": movie},
                    {"type": "text", "text": theatre},
                    {"type": "text", "text": date},
                    {"type": "text", "text": show_summary[:900]}
                ]
            }]
        }
    }
    r = requests.post(
        url, json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=20
    )
    r.raise_for_status()

def main():
    state = load_state()
    data = get_authorized_availability()

    if not is_open(data):
        print("No available show reported by the authorized feed.")
        return

    current = fingerprint(data)
    if current == state.get("last_fingerprint"):
        print("Availability unchanged; no duplicate alert.")
        return

    shows = data.get("shows", [])
    summary = ", ".join(
        f'{s.get("time", "Showtime TBA")} ({s.get("availability", "available")})'
        for s in shows
    ) or "Booking is reported open; check the booking page."

    booking_url = next(
        (s.get("booking_url") for s in shows if s.get("booking_url")),
        BOOKING_URL
    )
    message = (
        "🎬 BOOKING OPEN — Avengers: Doomsday\n"
        "📍 Prasads Multiplex, Hyderabad\n"
        "📅 17 December 2026\n"
        f"🕒 Shows: {summary}\n"
        "💺 Preference: Any available seats\n"
        f"🎟️ Book now: {booking_url}\n\n"
        "Open the link and select seats manually. Availability can change quickly."
    )

    # Send both notifications; if either fails, the workflow fails and state
    # is not updated, allowing a retry on the next run.
    telegram_notify(message)
    whatsapp_notify(
        CONFIG["movie"], CONFIG["theatre"], CONFIG["date"], summary, booking_url
    )

    state["last_fingerprint"] = current
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print("Telegram and WhatsApp alerts sent.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

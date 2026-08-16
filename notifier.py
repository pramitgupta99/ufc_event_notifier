#!/usr/bin/env python3
"""
UFC Main Event Email Notifier
------------------------------
Polls ESPN's public MMA scoreboard API and emails you the moment the UFC
main event fight of the current/next event flips from "scheduled" to
"in progress".

Usage:
    python notifier.py                 Run continuously (Ctrl+C to stop)
    python notifier.py --once          Check once and exit (prints status, no wait loop)
    python notifier.py --test-email    Send a test email to confirm SMTP config works

Setup:
    1. Copy config.example.json to config.json
    2. Fill in your SMTP sender email + app password + recipient email
    3. Run with --test-email first to confirm mail sending works
    4. Run normally and leave it running before/during a fight night
"""

import json
import os
import smtplib
import ssl
import sys
import time
import urllib.request
from datetime import datetime
from email.mime.text import MIMEText

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")
STATE_PATH = os.path.join(SCRIPT_DIR, "state.json")
ESPN_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard"

REQUIRED_CONFIG_KEYS = [
    "smtp_host",
    "smtp_port",
    "sender_email",
    "sender_app_password",
    "recipient_email",
]


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def load_config():
    if not os.path.exists(CONFIG_PATH):
        sys.exit(
            "Missing config.json.\n"
            "Copy config.example.json to config.json and fill in your email details, then run again."
        )
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    missing = [k for k in REQUIRED_CONFIG_KEYS if not cfg.get(k)]
    if missing:
        sys.exit(f"config.json is missing values for: {', '.join(missing)}")
    return cfg


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def fetch_scoreboard():
    # Note: ESPN's edge WAF 403s on browser-like User-Agent strings but allows
    # the urllib default ("Python-urllib/x.y") — so deliberately no custom UA here.
    with urllib.request.urlopen(ESPN_SCOREBOARD_URL, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_main_event(data):
    """Return details of the main event fight of today's/current UFC event, or None."""
    events = data.get("events") or []
    if not events:
        return None
    event = events[0]
    comps = event.get("competitions") or []
    if not comps:
        return None
    # The main event is the last fight on the card. ESPN buckets several
    # main-card fights under the same start timestamp, so a plain max-by-date
    # would tie and (with Python's max) resolve to the *first* of those tied
    # fights instead of the real main event. A stable sort by date preserves
    # each fight's original card-order position among ties, so the last
    # element after sorting is genuinely the last fight on the card.
    main = sorted(comps, key=lambda c: c.get("date", ""))[-1]
    fighters = [a["athlete"]["displayName"] for a in main.get("competitors", [])]
    status = main.get("status", {}).get("type", {})
    return {
        "event_name": event.get("name"),
        "fight_id": main.get("id"),
        "fighters": fighters,
        "state": status.get("state"),  # "pre", "in", or "post"
        "description": status.get("description"),
        "start_time": main.get("date"),
        "broadcast": main.get("broadcast"),
        "venue": (main.get("venue") or {}).get("fullName"),
    }


def send_email(cfg, subject, body):
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = cfg["sender_email"]
    msg["To"] = cfg["recipient_email"]

    context = ssl.create_default_context()
    with smtplib.SMTP(cfg["smtp_host"], int(cfg["smtp_port"])) as server:
        server.starttls(context=context)
        server.login(cfg["sender_email"], cfg["sender_app_password"])
        server.sendmail(cfg["sender_email"], [cfg["recipient_email"]], msg.as_string())


def check_once(cfg, state, notify=True):
    """Fetch scoreboard once, print status, and email if the main event just started.
    Returns True if a notification was sent."""
    data = fetch_scoreboard()
    main_fight = get_main_event(data)

    if not main_fight:
        log("No UFC event found right now.")
        return False

    fighters = " vs ".join(main_fight["fighters"]) or "TBD"
    log(f"{main_fight['event_name']} — main event {fighters}: {main_fight['description']}")

    fid = main_fight["fight_id"]
    prev = state.get(fid, {})

    if main_fight["state"] == "in" and not prev.get("notified"):
        if notify:
            subject = f"UFC Main Event is LIVE: {fighters}"
            body = (
                f"{main_fight['event_name']}\n"
                f"Main event: {fighters}\n"
                f"Venue: {main_fight.get('venue') or 'TBD'}\n"
                f"Broadcast: {main_fight.get('broadcast') or 'TBD'}\n\n"
                f"The main event just started — go watch!"
            )
            send_email(cfg, subject, body)
            log(f"Email sent to {cfg['recipient_email']}.")
        state[fid] = {"notified": True, "event_name": main_fight["event_name"]}
        save_state(state)
        return True

    if fid not in state:
        state[fid] = {"notified": False, "event_name": main_fight["event_name"]}
        save_state(state)

    return False


def main():
    args = sys.argv[1:]
    cfg = load_config()

    if "--test-email" in args:
        send_email(cfg, "UFC Notifier test email", "If you got this, your email setup works.")
        log(f"Test email sent to {cfg['recipient_email']}.")
        return

    state = load_state()

    if "--once" in args:
        check_once(cfg, state)
        return

    poll = int(cfg.get("poll_interval_seconds", 60))
    log(f"UFC main event notifier started. Polling every {poll}s. Press Ctrl+C to stop.")

    while True:
        try:
            check_once(cfg, state)
        except Exception as e:
            log(f"Error during check: {e}")
        time.sleep(poll)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Stopped.")

# UFC Main Event Email Notifier

Emails you the moment a UFC main event fight actually starts (not the
announced card time — the real walkout/start, detected live).

## How it works

Every `poll_interval_seconds` (default 60s), the app calls ESPN's public
MMA scoreboard API (`site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard`,
no API key needed) and looks at the last-scheduled fight on the current
UFC card — that's the main event. As soon as that fight's status flips
from "Scheduled" to "In Progress", it emails you once and remembers it
already notified you for that fight (so it won't spam you every minute
for the rest of the fight).

Accuracy depends on how quickly ESPN's feed updates — in practice that's
usually within a minute or so of the real start. This isn't affiliated
with UFC or ESPN, just using their public scoreboard data.

## Setup (one-time)

1. **Copy the config template:**
   ```
   copy config.example.json config.json
   ```

2. **Get a Gmail App Password** (needed because Gmail blocks plain-password
   SMTP login):
   - Turn on 2-Step Verification on the Gmail account you'll send *from*: https://myaccount.google.com/security
   - Then generate an app password: https://myaccount.google.com/apppasswords
   - Choose "Mail" as the app, generate, and copy the 16-character password.

3. **Edit `config.json`:**
   - `sender_email`: the Gmail address the app password belongs to
   - `sender_app_password`: the 16-character app password from step 2
   - `recipient_email`: where the alert should go (defaults to `gupta.pramit@gmail.com`)
   - `poll_interval_seconds`: how often to check (60 is a good default; don't go below ~30)

4. **Test it:**
   ```
   python notifier.py --test-email
   ```
   You should get a "UFC Notifier test email" in your inbox within a few seconds.

## Running it

Leave it running on a fight night:

```
python notifier.py
```

or just double-click `run.bat`.

It prints a status line every poll (event name, main event fighters, and
current status) so you can see it's alive. Press Ctrl+C (or close the
window) to stop it.

To check once and exit without looping (useful for testing or wiring into
your own scheduler):
```
python notifier.py --once
```

## Notes

- Nothing runs when there's no UFC event on ESPN's schedule that day — the
  app just logs "No UFC event found right now" and keeps polling.
- State (which fight it already emailed you about) is stored in `state.json`
  next to the script — delete it if you want to force a re-test.
- Your app password stays local in `config.json`. Don't commit or share that file.

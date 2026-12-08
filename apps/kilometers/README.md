# Kilometers (moved into the openBolle app)

**Kilometers has moved.** The trip log is now part of the openBolle phone app: *Je auto > Rittenregistratie*. Trips are
stored only on the phone, never on the openBolle server, and the round openBolle screen does not show them.

This server app (version 3) is no longer offered in the store (`uit_winkel: true` in `app.yaml`). It does not record
anything any more. It exists only so that people who had it get their old trips moved to the phone once:

1. The openBolle app sees that Kilometers is installed and reads the years from the screen (`export.jaren`).
2. Per year it fetches `POST /export`, which returns the trips in a fixed CSV form (`km/verhuis.py`).
3. After all years are stored on the phone, the app removes this app; the broker then deletes its storage.

If that fails (no internet), the server copy stays and the app tries again on the next start. People who only had the
app on openBolle (without the phone app) see a short note that Kilometers is now in the openBolle app.

Files: `plugin.py` (HTTP), `km/opslag.py` (reads version 1 and 2 storage), `km/ritten.py`, `km/tijd.py`,
`km/verhuis.py` (the CSV form). Tests: `python3 -m unittest discover -s test`.

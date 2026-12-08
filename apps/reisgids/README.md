# Reisgids

What is there to see nearby? Every place gets a card with its name, the distance, a short piece of text from Wikipedia (two to four sentences, visible right away) and one button: **Navigeer hierheen**. On openBolle you swipe through the places and see the short line. While driving you see only the name and distance of the first place. You do not need a Wikipedia account.

## For developers

This Python server app uses approximate location (about 1 km) and reads Wikipedia through the platform's approved network connection. See the permissions in [app.yaml](app.yaml).

One container serves every user, so the app shares its Wikipedia load:

- a cache per rounded location (7 days) and per article (14 days), for all users together;
- one rate for all users: one request at a time, at most one per second, with a cap per hour;
- identical requests that arrive together become one request;
- if Wikipedia is busy or down, the app shows the cached answer;
- User-Agent `openBolle/1.0 (+https://openbolle.nl)` and `maxlag=5`.

The platform switch `apps:reisgids` turns the app off; the broker then stops calling it.

Each card uses `tekst` (shown on openBolle), `uitleg` (the longer text, shown in the openBolle app), `bron` with `bron_url` (the article link, for CC BY-SA 4.0 attribution) and `naar` (Navigeer hierheen). The tools `in_de_buurt` and `vertel_over` remain for the voice assistant and are not shown on screen. Run `python3 -m unittest discover -s test` from this folder.

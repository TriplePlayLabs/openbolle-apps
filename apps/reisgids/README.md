# Reisgids

Open the app on Bolle to see nearby landmarks. Swipe through the cards for names, short descriptions and the source. Tap **Vertel** on a card to read its Wikipedia summary, swipe to read on, and tap **Terug** for the list. Taps work only while parked. You do not need a Wikipedia account.

## For developers

This Python server app uses approximate location for nearby results and reads Wikipedia through the platform's approved network connection. See the permissions in [app.yaml](app.yaml). The screen handles taps in `actie` (`vertel-<pageid>`, `terug`); the chosen place is kept in memory for ten minutes. The tools `in_de_buurt` and `vertel_over` remain for later. Run `python3 -m unittest discover -s test` from this folder.

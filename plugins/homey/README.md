# Homey

Control your **Homey Pro** by voice from the car: lights, sockets, the thermostat, flows and moods. A lock, the alarm or
the garage door only after you confirm, and never while driving.

Ask, for example: *"Doe de lampen in de woonkamer aan"*, *"Zet de verwarming op 20 graden"*,
*"Start de flow Bijna thuis"*, *"Is de voordeur op slot?"*

The user manual (Dutch) is in [handleiding.md](handleiding.md); the openBolle site shows it as the plugin's page.

## For plugin builders

This is the reference plugin for OAuth. The manifest describes the provider (`oauth`), the broker handles sign-in and
refreshing, and the plugin fetches a short-lived token per call (`GET /plugin/v1/oauth/token`). It can reach only
`api.athom.com` and your own Homey (`*.homeypro.net`), through the platform's outbound proxy.

Your password goes to Athom only. openBolle stores just the token, encrypted, and deletes it when you remove the plugin.

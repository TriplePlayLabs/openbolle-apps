# Homey

Tap the screen on openBolle to switch a light on, make the thermostat warmer or cooler, or start a favourite Homey flow. Taps work only while parked. Closing an open garage door or locking an open lock asks first; unlocking, the alarm and opening a garage door are not available from the car. A Homey alarm can appear on openBolle after a delay. Keep using your normal home alarm system.

Install the app, choose **Koppelen** and scan the QR code. Sign in at Athom to grant access to your Homey Pro. Your password stays with Athom. See the [Dutch setup guide](handleiding.md).

## For developers

This example shows how to connect a service account. The manifest names the provider. The broker handles sign-in and renewal. During a call the app can request a short-lived access token and use it with the approved hosts. Test the screen and alerts locally with `python3 -m unittest discover -s test` in this folder.

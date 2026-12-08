# Kilometers

Keep a mileage log by tapping. When you leave, open the app on openBolle and tap **Zakelijk** (business) or **Privé** (private). When you arrive, tap **Klaar**. The app estimates the distance from openBolle's rounded location while you drive. Adjust it with **+1 km**, **-1 km**, **+10 km** or **-10 km**, then tap **Bewaar**. **Wis rit** deletes the running trip, or else the latest trip, after you confirm.

The screen shows this month's business kilometres and an overview with private kilometres and this year's totals. Trips count towards the month they started, using Dutch time. Taps work only while the car is parked. While driving, openBolle shows the distance so far on one line.

The distance is an estimate: it adds up straight lines between locations rounded to about 1 km, and only while the car is driving. Without a connection in the car, nothing is measured; enter the distance with the buttons.

## For developers

This Python server app uses the broker's small storage area for each installation. openBolle needs a connection to the platform. The app itself calls no outside service. During a running trip it stores only the last rounded location; it is removed when the trip is saved or deleted. See the requested rights in [app.yaml](app.yaml). Run `python3 -m unittest discover -s test` from this folder.

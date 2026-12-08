"""Tijd in Nederland (Europe/Amsterdam) zonder tzdata, en korte Nederlandse datums."""
import calendar, time
from datetime import date, datetime, timedelta, timezone

MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
           "november", "december"]
DAGEN = ["ma", "di", "wo", "do", "vr", "za", "zo"]

def _laatste_zondag(jaar, maand):
    d = date(jaar, maand, calendar.monthrange(jaar, maand)[1])
    return d - timedelta(days=(d.weekday() + 1) % 7)

def ams(t=None):
    """Tijd in Nederland: CET, en CEST van de laatste zondag van maart tot de laatste van oktober (01:00 UTC)."""
    u = datetime.fromtimestamp(time.time() if t is None else t, timezone.utc)
    zomer_in = datetime.combine(_laatste_zondag(u.year, 3), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    zomer_uit = datetime.combine(_laatste_zondag(u.year, 10), datetime.min.time(), timezone.utc) + timedelta(hours=1)
    return (u + timedelta(hours=2 if zomer_in <= u < zomer_uit else 1)).replace(tzinfo=None)

def epoch_van_datum(d):
    """Een datum (oude ritten zonder tijd) als tijdstip: 12:00 in Nederland, ongeveer."""
    return int(datetime(d.year, d.month, d.day, 11, 0, tzinfo=timezone.utc).timestamp())

def jaar_van(t): return ams(t).year

def maand_van(t):
    d = ams(t)
    return f"{d.year:04d}-{d.month:02d}"

def uur(t): return ams(t).strftime("%H:%M")

def dag(t):
    """'8 dec'."""
    d = ams(t)
    return f"{d.day} {MAANDEN[d.month - 1][:3]}"

def datum(t):
    """'08-12-2026' (zoals Excel en de Belastingdienst het in Nederland lezen)."""
    return ams(t).strftime("%d-%m-%Y")

def wanneer(t):
    """'08:12' vandaag, anders '23 nov 08:12'."""
    return uur(t) if ams(t).date() == ams().date() else f"{dag(t)} {uur(t)}"

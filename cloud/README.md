# Orbit Cloud-Autopilot (Alpaca Paper)

Handelt den Ausbruch aus der Eröffnungsspanne auch dann, wenn das Handy aus ist.
Der GitHub-Zeitplan `.github/workflows/autopilot.yml` ruft an Börsentagen alle 5 Minuten
`python3 cloud/autotrade.py auto` auf. Das Skript entscheidet nach der Uhrzeit in New York:

| Zeit (New York) | Was passiert |
|-----------------|--------------|
| 9:45 bis 15:00  | Aktien im Fokus + US-Werte der Top 5 prüfen, Bracket-Orders anlegen (Kauf ab Spannen-Hoch, Stop Mitte der Spanne, Ziel 2R); Reste vom Vortag zuerst schließen |
| 15:00 bis 15:15 | nicht ausgelöste Einstiege streichen |
| ab 15:44        | alles glattstellen, keine Position über Nacht |

Nur **Alpaca Paper** (Übungsgeld): die Adresse ist fest im Code. Echtgeld geht damit nicht.
Regeln in `config.json`: max. Verlust je Trade (USD), max. Trades je Tag, max. Anteil am Konto je Position.

Schlüssel: als GitHub-Secrets `ALPACA_KEY_ID` und `ALPACA_SECRET_KEY` (Settings → Secrets and variables → Actions). Nie ins Repo legen.

Keine Anlageberatung. Die meisten Day-Trader verlieren Geld.

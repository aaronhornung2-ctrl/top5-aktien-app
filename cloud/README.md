# Orbit Cloud-Autopilot (Alpaca Paper)

Handelt den Ausbruch aus der Eröffnungsspanne auch dann, wenn das Handy aus ist.
Drei geplante Claude-Aufgaben rufen `autotrade.py` auf (Zeiten New York):

| Zeit  | Befehl                    | Was passiert |
|-------|---------------------------|--------------|
| 9:52  | `open --dry`, dann `open` | Spanne der ersten 15 Min., Bracket-Order: Kauf ab Spannen-Hoch, Stop in der Mitte der Spanne, Ziel 2R |
| 11:31 | `cutoff`                  | nicht ausgelöste Einstiege streichen |
| 15:44 | `close`                   | alles glattstellen, keine Position über Nacht |

Nur **Alpaca Paper** (Übungsgeld): die Adresse ist fest im Code. Echtgeld geht damit nicht.
Regeln in `config.json`: max. Verlust je Trade (USD), max. Trades je Tag, max. Anteil am Konto je Position.

Schlüssel: als Netzwerk-Secrets der Cloud-Umgebung für `paper-api.alpaca.markets` und
`data.alpaca.markets` (Header `APCA-API-KEY-ID` und `APCA-API-SECRET-KEY`). Nie ins Repo legen.

Keine Anlageberatung. Die meisten Day-Trader verlieren Geld.

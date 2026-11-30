#!/usr/bin/env python3
"""
Orbit Cloud-Autopilot: handelt den Ausbruch aus der Eröffnungsspanne (15 Min.) mit
Alpaca PAPER (Übungsgeld), auch wenn Aarons Handy aus ist. Läuft in geplanten
Claude-Aufgaben. Nur Standardbibliothek.

Sicherheit: spricht ausschließlich mit paper-api.alpaca.markets. Echtgeld ist im
Code nicht möglich.

Schlüssel: entweder als Netzwerk-Secrets der Cloud-Umgebung (Header
APCA-API-KEY-ID und APCA-API-SECRET-KEY werden vom Proxy eingefügt) oder als
Umgebungsvariablen ALPACA_KEY_ID / ALPACA_SECRET_KEY.

Befehle:
  status                 Konto, Positionen, heutige Orders
  open [--dry] [--only SYM,SYM]
                         nach 9:45 New York: Pläne berechnen und Bracket-Orders
                         (Kauf-Stop über dem Spannen-Hoch, Stop, Ziel) anlegen
  cutoff                 nicht ausgelöste Einstiegs-Orders streichen
  close                  alle Orbit-Orders streichen, Orbit-Positionen verkaufen
"""
import json, math, os, sys, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRADE = "https://paper-api.alpaca.markets"   # fest: nur Übungsgeld
DATA = "https://data.alpaca.markets"
TAG = "orbit-cloud"

CFG = {"maxLoss": 50.0, "maxTrades": 3, "maxPosPct": 25.0, "orMinutes": 15, "targetR": 2.0,
       "minPrice": 5.0, "extra": ["NVDA", "AMD", "AAPL", "MSFT", "META", "AMZN", "TSLA", "PLTR"],
       "inplayTop": 8, "minRelVol": 1.5,
       "universe": ("AAPL MSFT NVDA AMZN GOOGL META TSLA AVGO JPM LLY V UNH XOM MA COST ABBV MRK CVX WMT BAC CRM ADBE NFLX AMD ORCL "
                    "ACN MCD CSCO ABT DIS WFC INTC VZ TXN QCOM INTU AMGN IBM CAT GS AMAT MS BA UBER ABNB SHOP PYPL PLTR SNOW COIN "
                    "MU PANW CRWD SMCI ARM DELL SOFI HOOD MARA AFRM DKNG PWR GE F GM RIVN LCID NKE DAL UAL CCL OXY FSLR ENPH").split()}
try:
    CFG.update(json.load(open(os.path.join(HERE, "config.json"))))
except FileNotFoundError:
    pass


def req(method, url, body=None):
    h = {"Accept": "application/json"}
    if os.environ.get("ALPACA_KEY_ID"):
        h["APCA-API-KEY-ID"] = os.environ["ALPACA_KEY_ID"]
        h["APCA-API-SECRET-KEY"] = os.environ.get("ALPACA_SECRET_KEY", "")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=30) as f:
            t = f.read().decode()
            return json.loads(t) if t else None
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:300]
        if e.code in (401, 403):
            raise SystemExit(f"FEHLER {e.code}: Alpaca-Schlüssel fehlen oder sind falsch (Netzwerk-Secrets der Cloud-Umgebung prüfen). {msg}")
        raise RuntimeError(f"{method} {url} -> {e.code}: {msg}")


def tr(method, path, body=None):
    return req(method, TRADE + path, body)


def today_ny():
    return datetime.now(NY).date().isoformat()


def ours(o):
    return (o.get("client_order_id") or "").startswith(TAG)


def inplay():
    """Aktien im Fokus: Volumen der ersten 15 Minuten heute im Vergleich zu den letzten 10 Tagen."""
    U = [s for s in CFG["universe"]]
    start = (datetime.now(NY) - timedelta(days=16)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out, tok = {}, None
    while True:
        q = urllib.parse.urlencode({"symbols": ",".join(U), "timeframe": "15Min", "start": start, "feed": "iex", "limit": 10000, "adjustment": "raw"})
        r = req("GET", f"{DATA}/v2/stocks/bars?{q}" + (f"&page_token={tok}" if tok else ""))
        for s, L in (r.get("bars") or {}).items():
            out.setdefault(s, []).extend(L)
        tok = r.get("next_page_token")
        if not tok:
            break
    d, res = datetime.now(NY).date(), []
    for s, L in out.items():
        first = {}
        for b in L:
            t = datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
            if t.hour == 9 and t.minute == 30:
                first[t.date()] = b["v"]
        if d not in first:
            continue
        prev = [v for k, v in sorted(first.items()) if k < d][-10:]
        if len(prev) < 3 or not sum(prev):
            continue
        rv = first[d] / (sum(prev) / len(prev))
        if rv >= CFG["minRelVol"]:
            res.append((rv, s))
    res.sort(reverse=True)
    return [(s, round(rv, 1)) for rv, s in res[:CFG["inplayTop"]]]


def candidates():
    syms = []
    try:
        P = json.load(open(os.path.join(ROOT, "picks.json")))
        for p in P["days"][0]["picks"]:
            y = p.get("y") or ""
            if y and "." not in y and "=" not in y:
                syms.append(y)
    except Exception as e:
        print("Hinweis: picks.json nicht lesbar:", e)
    try:
        ip = inplay()
        if ip:
            print("Aktien im Fokus heute: " + ", ".join(f"{s} {rv}x" for s, rv in ip))
        for s, _ in ip:
            if s not in syms:
                syms.append(s)
    except Exception as e:
        print("Hinweis: Aktien im Fokus nicht ermittelbar:", e)
    for s in CFG["extra"]:
        if s not in syms:
            syms.append(s)
    return syms[:30]


def bars_today(syms):
    d = today_ny()
    start = datetime.fromisoformat(d + "T09:30:00").replace(tzinfo=NY).astimezone(timezone.utc)
    q = urllib.parse.urlencode({"symbols": ",".join(syms), "timeframe": "5Min", "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "feed": "iex", "limit": 10000, "adjustment": "raw"})
    out, tok = {}, None
    while True:
        r = req("GET", f"{DATA}/v2/stocks/bars?{q}" + (f"&page_token={tok}" if tok else ""))
        for s, L in (r.get("bars") or {}).items():
            out.setdefault(s, []).extend(L)
        tok = r.get("next_page_token")
        if not tok:
            return out


def plan(sym, bars, now_ny, equity):
    """Plan aus den 5-Min.-Balken: Spanne der ersten orMinutes, Kauf-Stop 1 Cent darüber."""
    n = CFG["orMinutes"] // 5
    B = []
    for b in bars:
        t = datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
        if t.date() == now_ny.date() and t + timedelta(minutes=5) <= now_ny:
            B.append((t, b))
    if len(B) < n:
        return None, "Spanne noch nicht fertig"
    orb = [b for _, b in B[:n]]
    hi, lo, last = max(b["h"] for b in orb), min(b["l"] for b in orb), B[-1][1]["c"]
    if last < CFG["minPrice"]:
        return None, "Kurs unter %.0f $" % CFG["minPrice"]
    if any(b["c"] > hi for _, b in B[n:]) or last > hi:
        return None, "schon ausgebrochen, kein Hinterherlaufen"
    entry = round(hi + 0.01, 2)
    stop = round((hi + lo) / 2, 2)
    risk = round(entry - stop, 2)
    if risk <= 0.01 or risk / entry > 0.05:
        return None, "Spanne zu eng oder zu weit"
    target = round(entry + CFG["targetR"] * risk, 2)
    qty = math.floor(CFG["maxLoss"] / risk)
    qty = min(qty, math.floor(equity * CFG["maxPosPct"] / 100 / entry))
    if qty < 1:
        return None, "Stückzahl 0"
    return {"sym": sym, "qty": qty, "entry": entry, "stop": stop, "target": target, "risk": risk,
            "maxLoss": round(qty * risk, 2), "orHigh": hi, "orLow": lo, "last": last}, None


def cmd_status():
    a = tr("GET", "/v2/account")
    print(f"Konto (Alpaca Paper): Wert {a['equity']} $, Kaufkraft {a['buying_power']} $")
    for p in tr("GET", "/v2/positions"):
        print(f"  Position {p['symbol']}: {p['qty']} Stk., Einstand {p['avg_entry_price']}, jetzt {p['current_price']}, offen {p['unrealized_pl']} $")
    after = datetime.now(NY).replace(hour=0, minute=0).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for o in tr("GET", f"/v2/orders?status=all&after={after}&nested=true&limit=100"):
        if ours(o):
            print(f"  Order {o['symbol']} {o['side']} {o['qty']} {o['type']} {o.get('stop_price') or ''} -> {o['status']}")


def leftover():
    """Sicherheitsnetz: Orbit-Positionen von früheren Tagen (falls das Glattstellen am Abend ausfiel) schließen."""
    d = today_ny().replace("-", "")
    old = set()
    for o in tr("GET", "/v2/orders?status=all&limit=500&nested=true"):
        cid = o.get("client_order_id") or ""
        if cid.startswith(TAG) and not cid.startswith(f"{TAG}-{d}"):
            old.add(o["symbol"])
    for p in tr("GET", "/v2/positions"):
        if p["symbol"] in old:
            tr("DELETE", f"/v2/positions/{p['symbol']}")
            print(f"Sicherheitsnetz: {p['symbol']} vom Vortag glattgestellt ({p['qty']} Stk., {p['unrealized_pl']} $)")


def cmd_open(dry, only):
    clock = tr("GET", "/v2/clock")
    if not clock["is_open"]:
        print("Börse heute geschlossen (Feiertag oder Wochenende). Nichts zu tun."); return
    now = datetime.now(NY)
    if now.hour * 60 + now.minute < 570 + CFG["orMinutes"]:
        print("Spanne noch nicht fertig. Später erneut."); return
    if not dry:
        leftover()
    a = tr("GET", "/v2/account")
    if a.get("trading_blocked"):
        raise SystemExit("Konto gesperrt.")
    equity = float(a["equity"])
    d = today_ny().replace("-", "")
    have = {o["symbol"] for o in tr("GET", "/v2/orders?status=all&limit=200") if (o.get("client_order_id") or "").startswith(f"{TAG}-{d}")}
    have |= {p["symbol"] for p in tr("GET", "/v2/positions")}
    syms = [s for s in (only or candidates()) if s not in have]
    slots = CFG["maxTrades"] - len([s for s in have])
    print(f"Prüfe {len(syms)} Aktien, freie Plätze heute: {max(0, slots)}")
    if not syms or slots <= 0:
        return
    B = bars_today(syms)
    plans = []
    for s in syms:
        p, why = plan(s, B.get(s, []), now, equity)
        print(f"  {s}: " + (f"PLAN {p['qty']} Stk., Kauf ab {p['entry']}, Stop {p['stop']}, Ziel {p['target']}, max. Verlust {p['maxLoss']} $ (jetzt {p['last']})" if p else why))
        if p:
            plans.append(p)
    plans.sort(key=lambda p: (p["entry"] - p["last"]) / p["risk"])  # am nächsten am Ausbruch zuerst
    plans = plans[:slots]
    if dry:
        print("PLÄNE_JSON " + json.dumps(plans)); return
    for p in plans:
        body = {"symbol": p["sym"], "qty": str(p["qty"]), "side": "buy", "type": "stop", "stop_price": f"{p['entry']:.2f}",
                "time_in_force": "day", "order_class": "bracket", "client_order_id": f"{TAG}-{d}-{p['sym']}",
                "take_profit": {"limit_price": f"{p['target']:.2f}"}, "stop_loss": {"stop_price": f"{p['stop']:.2f}"}}
        try:
            o = tr("POST", "/v2/orders", body)
        except RuntimeError as e:
            # Rückfall: Stop-Limit-Einstieg (Limit 0,2R über dem Auslöser, damit kein Kauf weit darüber)
            body.update(type="stop_limit", limit_price=f"{p['entry'] + round(0.2 * p['risk'], 2):.2f}")
            try:
                o = tr("POST", "/v2/orders", body)
            except RuntimeError as e2:
                print(f"FEHLER {p['sym']}: {e} / {e2}"); continue
        print(f"ANGELEGT {p['sym']}: {p['qty']} Stk. Kauf ab {p['entry']}, Stop {p['stop']}, Ziel {p['target']} ({o['type']}, {o['status']})")


def cmd_cutoff():
    n = 0
    for o in tr("GET", "/v2/orders?status=open&nested=true&limit=200"):
        if ours(o) and o["side"] == "buy" and o["status"] in ("new", "accepted", "pending_new"):
            tr("DELETE", f"/v2/orders/{o['id']}"); n += 1
            print(f"Gestrichen: Einstieg {o['symbol']} (nicht ausgelöst)")
    print(f"{n} Einstiegs-Orders gestrichen.")


def cmd_close():
    syms = set()
    for o in tr("GET", "/v2/orders?status=all&limit=200&nested=true"):
        if ours(o):
            syms.add(o["symbol"])
            if o["status"] in ("new", "accepted", "held", "pending_new", "partially_filled"):
                try: tr("DELETE", f"/v2/orders/{o['id']}")
                except RuntimeError: pass
    for p in tr("GET", "/v2/positions"):
        if p["symbol"] in syms:
            tr("DELETE", f"/v2/positions/{p['symbol']}")
            print(f"Glattgestellt: {p['symbol']} {p['qty']} Stk., Ergebnis etwa {p['unrealized_pl']} $")
    print("Abend-Glattstellung fertig.")


def cmd_auto():
    """Für den GitHub-Zeitplan (alle 5 Min.): entscheidet nach der Uhrzeit in New York, was zu tun ist."""
    now = datetime.now(NY)
    m = now.hour * 60 + now.minute
    if now.weekday() >= 5:
        print("Wochenende."); return
    if 570 + CFG["orMinutes"] <= m < CFG.get("noAfter", 690):
        cmd_open(False, None)
    elif CFG.get("noAfter", 690) <= m < CFG.get("noAfter", 690) + 15:
        cmd_cutoff()
    elif m >= CFG.get("flatBy", 944):
        cmd_close()
    else:
        print(f"{now:%H:%M} New York: nichts zu tun.")


if __name__ == "__main__":
    a = sys.argv[1:] or ["status"]
    only = None
    if "--only" in a:
        only = [s.strip().upper() for s in a[a.index("--only") + 1].split(",") if s.strip()]
    {"status": cmd_status, "auto": cmd_auto, "open": lambda: cmd_open("--dry" in a, only), "cutoff": cmd_cutoff, "close": cmd_close}[a[0]]()

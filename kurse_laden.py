"""Lädt Tageskurse (Schlusskurse) für alle Werte aus symbole.txt von Yahoo Finance
und schreibt je Wert eine CSV-Datei nach daten/<Name>.csv im Format des Trading-Codes:
timestamp,open,high,low,close,adjusted_close,volume (neueste Zeile zuerst).
Zusätzlich daten/_status.json mit letztem Kursdatum je Wert und Fehlerliste.
"""
import json, os, sys, time, datetime as dt
import yfinance as yf

START = '2005-01-01'
OUT = 'daten'
os.makedirs(OUT, exist_ok=True)

paare = []
for zeile in open('symbole.txt', encoding='utf-8'):
    zeile = zeile.strip()
    if zeile and not zeile.startswith('#'):
        name, ticker = zeile.split()
        paare.append((name, ticker))

status, fehler = {}, {}
for name, ticker in paare:
    df = None
    for versuch in range(3):
        try:
            df = yf.download(ticker, start=START, auto_adjust=False, progress=False, threads=False)
            if df is not None and hasattr(df.columns, 'nlevels') and df.columns.nlevels > 1:
                df.columns = df.columns.get_level_values(0)   # Spalten (Preisart, Ticker) -> Preisart
            if df is not None and len(df):
                break
        except Exception as e:  # Netzwerk- oder Formatfehler: kurz warten, erneut versuchen
            fehler[name] = str(e)[:200]
        time.sleep(2 + 3 * versuch)
    if df is None or not len(df):
        fehler.setdefault(name, 'keine Daten')
        continue
    fehler.pop(name, None)
    df = df.dropna(subset=['Close'])
    out = df.rename(columns={'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close',
                             'Adj Close': 'adjusted_close', 'Volume': 'volume'})
    cols = ['open', 'high', 'low', 'close'] + [c for c in ['adjusted_close', 'volume'] if c in out]
    out = out[cols].copy()
    if name == 'EURUSD':           # Wechselkurs: nur OHLC, wie bisher
        out = out[['open', 'high', 'low', 'close']]
    out.index = out.index.strftime('%Y-%m-%d')
    out.index.name = 'timestamp'
    out = out.sort_index(ascending=False).round(6)
    out.to_csv(f'{OUT}/{name}.csv')
    status[name] = {'ticker': ticker, 'von': out.index[-1], 'bis': out.index[0], 'zeilen': len(out)}
    time.sleep(0.5)

json.dump({'abgerufen_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'anzahl_ok': len(status), 'anzahl_fehler': len(fehler),
           'werte': status, 'fehler': fehler},
          open(f'{OUT}/_status.json', 'w'), ensure_ascii=False, indent=1)
print(f'OK: {len(status)}  Fehler: {len(fehler)}  {sorted(fehler)}')
sys.exit(0 if len(status) >= 0.9 * len(paare) else 1)   # Lauf rot markieren, wenn >10 % fehlen

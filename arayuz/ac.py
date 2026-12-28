#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Robot kol ekranini acar.

  py -3.12 arayuz/ac.py            ekran tarayicida acilir (http://127.0.0.1:8765, yalniz bu bilgisayarda)
  py -3.12 arayuz/ac.py --sahte    kola ve kameralara baglanmadan denemek icin

Kapatmak icin bu pencerede Ctrl+C. Kol o sirada oynuyorsa durdurulur.
"""
import argparse
import os
import sys
import urllib.request
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sahte", action="store_true", help="sahte kol ve cizilmis goruntulerle; gercek kola baglanmaz")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--tarayici-acma", action="store_true")
    a = ap.parse_args()
    import sunucu
    port = a.port or sunucu.PORT + (1 if a.sahte else 0)
    adres = "http://127.0.0.1:{}/".format(port)
    try:
        if a.sahte:
            import sahte
            kok, ortam = sahte.kopya()
            durum = sunucu.Durum(kok, ortam, ek_denemeler=[sunucu.KOK])
            print("Sahte kol. Kayıtlar:", kok)
        else:
            durum = sunucu.Durum()
        s, adres = sunucu.kur(durum, port)
    except OSError:
        try:                                     # zaten acik: ayni ekrani goster
            urllib.request.urlopen(adres + "api/sabit", timeout=3).read()
        except OSError:
            print("{} numaralı kapı başka bir programda. --port ile başka bir numara verin.".format(port))
            return 1
        print("Ekran zaten açık:", adres)
        webbrowser.open(adres)
        return 0
    print("Robot kol ekranı:", adres)
    print("Kapatmak için Ctrl+C.")
    if not a.tarayici_acma:
        webbrowser.open(adres)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        print("Kapanıyor.")
    finally:
        durum.kapat()
        s.server_close()
    return 0


if __name__ == "__main__":
    if os.name == "nt":
        for f in (sys.stdout, sys.stderr):
            f.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())

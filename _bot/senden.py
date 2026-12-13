"""Bestätigung und Instagram-Paket an Tina/Henning schicken.

  python3 _bot/senden.py <termin-N.json> <termin-N-ergebnis.json>
"""
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)


def senden(termin, ergebnis, tg=None):
    if tg is None:
        import telegram as tg
    chat = termin["chat_id"]
    tg.senden_text(chat, ergebnis["bestaetigung"])
    if ergebnis.get("insta_datei"):
        art = "Video" if ergebnis["insta_datei"].endswith(".mp4") else "Bild"
        tg.senden_datei(chat, ergebnis["insta_datei"], "Instagram-%s (4:5)" % art)
        if termin.get("insta_text"):
            tg.senden_text(chat, termin["insta_text"])


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        t = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        e = json.load(f)
    senden(t, e)
    print("Gesendet an", t["chat_id"])

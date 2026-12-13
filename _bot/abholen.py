"""Neue Telegram-Nachrichten abholen.

  python3 _bot/abholen.py <arbeitsordner>
      schreibt <arbeitsordner>/auftraege.json, lädt Medien nach
      <arbeitsordner>/medien/. Druckt NICHTS, wenn nichts zu tun ist.
  python3 _bot/abholen.py --bestaetigen <letzte_update_id>
      markiert alles bis einschließlich dieser ID bei Telegram als erledigt.
"""
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import telegram  # noqa: E402


def bestaetigen(api, letzte):
    api("getUpdates", offset=int(letzte) + 1, timeout=0)


def main(argv, api=None, lade=None, erlaubt=None):
    api = api or telegram.api
    lade = lade or telegram.herunterladen
    if argv[0] == "--bestaetigen":
        bestaetigen(api, argv[1])
        print("Bestätigt bis", argv[1])
        return 0

    ordner = argv[0]
    if erlaubt is None:
        if not os.environ.get("TELEGRAM_TOKEN"):
            sys.exit("FEHLER: Umgebungsvariable TELEGRAM_TOKEN fehlt.")
        erlaubt = telegram.erlaubte_ids(os.environ.get("ERLAUBTE_IDS", ""))
    if not erlaubt:
        sys.exit("FEHLER: ERLAUBTE_IDS ist leer oder fehlt. Ohne sie würde jeder Beitrag verworfen.")
    updates = api("getUpdates", timeout=0, allowed_updates=["message"])
    if not updates:
        print("NICHTS")
        return 0
    letzte = max(u["update_id"] for u in updates)
    liste = telegram.auftraege(updates, erlaubt)
    if not liste:
        bestaetigen(api, letzte)
        print("NICHTS")
        return 0

    os.makedirs(os.path.join(ordner, "medien"), exist_ok=True)
    for i, a in enumerate(liste):
        for j, m in enumerate(a["medien"]):
            if not m["zu_gross"]:
                try:
                    m["pfad"] = os.path.relpath(lade(m["file_id"], os.path.join(ordner, "medien", "a%d-%d" % (i, j))), ordner)
                except Exception as fehler:  # ein kaputter Beitrag soll die anderen nicht blockieren
                    m["fehler"] = str(fehler)
    with open(os.path.join(ordner, "auftraege.json"), "w", encoding="utf-8") as f:
        json.dump({"letzte_update_id": letzte, "auftraege": liste}, f, ensure_ascii=False, indent=2)
    print("%d Auftrag/Aufträge in %s" % (len(liste), os.path.join(ordner, "auftraege.json")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

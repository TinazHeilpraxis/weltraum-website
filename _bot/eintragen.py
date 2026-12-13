"""Einen Termin aus termin.json in index.html eintragen, ersetzen oder entfernen.

  python3 _bot/eintragen.py <arbeitsordner>/termin-N.json

Schreibt Web-Medien nach bilder/, das Instagram-Paket nach
<arbeitsordner>/insta/, ändert index.html und legt das Ergebnis als
termin-N-ergebnis.json daneben (wird auch gedruckt).
"""
import datetime
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import seite  # noqa: E402

LINK = "https://weltraum.salon/#aktuell"


def _wann(t):
    d = datetime.date.fromisoformat(t["datum"])
    wann = "%s %d.%d." % (seite.wochentag(t["datum"]), d.day, d.month)
    return "%s, %s" % (wann, t["zeit"]) if t.get("zeit") else wann


def _kurz(datum):
    d = datetime.date.fromisoformat(datum)
    return "%s %d.%d." % (seite.wochentag(datum), d.day, d.month)


def ausfuehren(termin_pfad, seite_dir=None, medien=None, heute=None):
    heute = heute or datetime.date.today().isoformat()
    if medien is None:
        import medien as medien_mod
        medien = medien_mod
    seite_dir = seite_dir or os.path.dirname(HIER)
    arbeit = os.path.dirname(os.path.abspath(termin_pfad))
    index = os.path.join(seite_dir, "index.html")
    with open(termin_pfad, encoding="utf-8") as f:
        t = json.load(f)
    with open(index, encoding="utf-8") as f:
        html = f.read()

    erg = {"ergebnis": None, "bestaetigung": None, "insta_datei": None}
    if t["aktion"] == "weg":
        neu, treffer = seite.entfernen(html, t["titel"])
        if len(treffer) == 1:
            erg.update(ergebnis="entfernt", bestaetigung="Rausgenommen: %s" % treffer[0])
            html = neu
        elif treffer:
            erg.update(ergebnis="mehrdeutig", bestaetigung="Mehrere passen: %s – schreib den Titel genauer."
                       % ", ".join(treffer))
        else:
            erg.update(ergebnis="nicht_gefunden", bestaetigung="Nichts gefunden zu „%s“. Steht der Termin noch in AKTUELL?"
                       % t["titel"])
    else:
        name = medien.dateiname(t["titel"], t["datum"])
        quelle = os.path.join(arbeit, t["quelle"])
        os.makedirs(os.path.join(arbeit, "insta"), exist_ok=True)
        if t.get("ist_video"):
            web = {"video": "bilder/%s.mp4" % name, "poster": "bilder/%s.jpg" % name}
            medien.web_video(quelle, os.path.join(seite_dir, web["video"]), os.path.join(seite_dir, web["poster"]))
            insta = os.path.join(arbeit, "insta", name + ".mp4")
            medien.insta_video(quelle, insta)
        else:
            web = {"bild": "bilder/%s.jpg" % name}
            medien.web_bild(quelle, os.path.join(seite_dir, web["bild"]))
            insta = os.path.join(arbeit, "insta", name + ".jpg")
            medien.insta_bild(quelle, insta)
        alt = seite.finde_ersatz(html, t["titel"], t.get("quelle_id"), heute)
        html, ergebnis = seite.eintragen(html, seite.kasten_html(t, web), t["titel"], t["bis"],
                                         quelle=t.get("quelle_id"), heute=heute)
        wort = "Ist online" if ergebnis == "neu" else "Ersetzt"
        vorher = " (vorher %s)" % _kurz(alt["bis"]) if alt and alt["bis"] != t["bis"] else ""
        erg.update(ergebnis=ergebnis, insta_datei=insta,
                   bestaetigung="%s: %s – %s%s\n%s" % (wort, _wann(t), t["titel"], vorher, LINK))

    seite.pruefen(html)
    with open(index, "w", encoding="utf-8") as f:
        f.write(html)
    with open(termin_pfad[:-5] + "-ergebnis.json", "w", encoding="utf-8") as f:
        json.dump(erg, f, ensure_ascii=False, indent=2)
    return erg


if __name__ == "__main__":
    print(json.dumps(ausfuehren(sys.argv[1]), ensure_ascii=False))

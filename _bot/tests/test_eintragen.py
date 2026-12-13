import json
import os
import shutil
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import eintragen  # noqa: E402
import senden  # noqa: E402


class FakeMedien:
    """Ersetzt ImageMagick/ffmpeg: schreibt nur Platzhalterdateien."""

    def __init__(self):
        self.aufrufe = []
        import medien
        self.dateiname = medien.dateiname

    def _f(self, name, *ziele):
        self.aufrufe.append(name)
        for z in ziele:
            open(z, "w").close()

    def web_bild(self, q, z): self._f("web_bild", z)
    def insta_bild(self, q, z): self._f("insta_bild", z)
    def web_video(self, q, z, p): self._f("web_video", z, p)
    def insta_video(self, q, z): self._f("insta_video", z)


NEU = {
    "aktion": "neu", "titel": "Winterjam", "datum": "2026-12-15", "zeit": "20 Uhr", "bis": "2026-12-15",
    "art": "Open Stage", "unter": ["Alle dürfen mitspielen."], "zusatz_fett": "Spenden", "zusatz": "",
    "mehr_lesen": ["Kommt vorbei."], "alt": "Plakat Winterjam", "quelle": "medien/a0-0.jpg",
    "ist_video": False, "chat_id": 111, "insta_text": "Winterjam!",
}


class TestEintragen(unittest.TestCase):
    def setUp(self):
        self.seite = tempfile.mkdtemp()
        self.arbeit = tempfile.mkdtemp()
        shutil.copy(os.path.join(HIER, "beispiel.html"), os.path.join(self.seite, "index.html"))
        os.makedirs(os.path.join(self.seite, "bilder"))
        self.medien = FakeMedien()

    def tearDown(self):
        shutil.rmtree(self.seite)
        shutil.rmtree(self.arbeit)

    def lauf(self, termin):
        pfad = os.path.join(self.arbeit, "termin-1.json")
        with open(pfad, "w") as f:
            json.dump(termin, f)
        erg = eintragen.ausfuehren(pfad, seite_dir=self.seite, medien=self.medien, heute="2026-12-11")
        with open(os.path.join(self.seite, "index.html")) as f:
            return erg, f.read()

    def test_neu_ergibt_bestaetigung(self):
        erg, html = self.lauf(NEU)
        self.assertEqual(erg["ergebnis"], "neu")
        self.assertEqual(erg["bestaetigung"], "Ist online: Di 15.12., 20 Uhr – Winterjam\nhttps://weltraum.salon/#aktuell")
        self.assertIn("<h3>Winterjam</h3>", html)
        self.assertIn('src="bilder/winterjam-2026-12-15.jpg"', html)
        self.assertTrue(os.path.exists(os.path.join(self.seite, "bilder", "winterjam-2026-12-15.jpg")))
        self.assertEqual(erg["insta_datei"], os.path.join(self.arbeit, "insta", "winterjam-2026-12-15.jpg"))
        self.assertTrue(os.path.exists(erg["insta_datei"]))
        with open(os.path.join(self.arbeit, "termin-1-ergebnis.json")) as f:
            self.assertEqual(json.load(f), erg)

    def test_ersetzt_meldet_ersetzt(self):
        erg, html = self.lauf(dict(NEU, titel="Cozy", datum="2026-12-20", bis="2026-12-20", zeit="16–21 Uhr"))
        self.assertEqual(erg["ergebnis"], "ersetzt")
        self.assertTrue(erg["bestaetigung"].startswith("Ersetzt: So 20.12., 16–21 Uhr – Cozy"))

    def test_video_nutzt_video_funktionen(self):
        erg, html = self.lauf(dict(NEU, ist_video=True, quelle="medien/a0-0.mp4"))
        self.assertEqual(self.medien.aufrufe, ["web_video", "insta_video"])
        self.assertIn('<video data-ton src="bilder/winterjam-2026-12-15.mp4" poster="bilder/winterjam-2026-12-15.jpg"', html)
        self.assertTrue(erg["insta_datei"].endswith(".mp4"))

    def test_weg_eindeutig(self):
        erg, html = self.lauf({"aktion": "weg", "titel": "Boris", "chat_id": 111})
        self.assertEqual(erg["ergebnis"], "entfernt")
        self.assertEqual(erg["bestaetigung"], "Rausgenommen: Boris Steinberg")
        self.assertNotIn("<h3>Boris Steinberg</h3>", html)

    def test_weg_mehrdeutig_aendert_nichts(self):
        self.lauf(dict(NEU, titel="Jam im Winter"))
        with open(os.path.join(self.seite, "index.html")) as f:
            vorher = f.read()
        erg, html = self.lauf({"aktion": "weg", "titel": "Jam", "chat_id": 111})
        self.assertEqual(erg["ergebnis"], "mehrdeutig")
        self.assertEqual(html, vorher)
        self.assertIn("Jam mit Mouna und Jeff", erg["bestaetigung"])
        self.assertIn("schreib den Titel genauer", erg["bestaetigung"])

    def test_weg_nicht_gefunden(self):
        erg, _ = self.lauf({"aktion": "weg", "titel": "Gibtsnicht", "chat_id": 111})
        self.assertEqual(erg["ergebnis"], "nicht_gefunden")
        self.assertEqual(erg["bestaetigung"], "Nichts gefunden zu „Gibtsnicht“. Steht der Termin noch in AKTUELL?")

    def test_ersetzt_mit_neuem_datum_nennt_altes(self):
        erg, _ = self.lauf(dict(NEU, titel="Cozy", datum="2026-12-27", bis="2026-12-27", zeit="16–21 Uhr"))
        self.assertTrue(erg["bestaetigung"].startswith("Ersetzt: So 27.12., 16–21 Uhr – Cozy (vorher So 20.12.)"))

    def test_quelle_id_landet_im_kasten(self):
        _, html = self.lauf(dict(NEU, quelle_id="UNI7"))
        self.assertIn('data-quelle="UNI7"', html)


class FakeTg:
    def __init__(self):
        self.aufrufe = []

    def senden_text(self, chat_id, text): self.aufrufe.append(("text", chat_id, text))
    def senden_datei(self, chat_id, pfad, beschriftung=""): self.aufrufe.append(("datei", chat_id, beschriftung))


class TestAntworten(unittest.TestCase):
    def test_antwort_mit_apostroph(self):
        import antworten
        tg = FakeTg()
        antworten.main(["111", "Geht's?"], tg=tg)
        self.assertEqual(tg.aufrufe, [("text", 111, "Geht's?")])


class TestSenden(unittest.TestCase):
    def test_reihenfolge(self):
        tg = FakeTg()
        senden.senden({"chat_id": 111, "insta_text": "Text!"},
                      {"bestaetigung": "Ist online: x", "insta_datei": "/tmp/a.jpg"}, tg=tg)
        self.assertEqual(tg.aufrufe, [("text", 111, "Ist online: x"), ("datei", 111, "Instagram-Bild (4:5)"),
                                      ("text", 111, "Text!")])

    def test_weg_nur_bestaetigung(self):
        tg = FakeTg()
        senden.senden({"chat_id": 111}, {"bestaetigung": "Rausgenommen: X", "insta_datei": None}, tg=tg)
        self.assertEqual(tg.aufrufe, [("text", 111, "Rausgenommen: X")])


if __name__ == "__main__":
    unittest.main()

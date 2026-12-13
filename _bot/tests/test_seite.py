import os
import re
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import seite  # noqa: E402

with open(os.path.join(HIER, "beispiel.html"), encoding="utf-8") as f:
    BEISPIEL = f.read()

COZY = {
    "titel": "Cozy",
    "datum": "2026-12-20",
    "zeit": "16–21 Uhr",
    "bis": "2026-12-20",
    "art": "hosted by Alma∞Omega und Weltraum",
    "unter": ["Glühwein oder Kakao, gute Gespräche."],
    "zusatz_fett": "Spenden 5–10–15 €",
    "zusatz": "Bringt gerne was fürs Buffet mit!",
    "mehr_lesen": ["Absatz eins.", "Absatz zwei."],
    "alt": "Plakat COZY",
}


def termin(**kw):
    t = dict(COZY)
    t.update(kw)
    return t


def titel_in_aktuell(html):
    a = html.index('id="aktuell"')
    e = html.index("</section>", a)
    return re.findall(r"<h3>(.*?)</h3>", html[a:e])


class TestSeite(unittest.TestCase):
    def test_wochentag(self):
        self.assertEqual(seite.wochentag("2026-12-20"), "So")
        self.assertEqual(seite.wochentag("2026-12-19"), "Sa")

    def test_kasten_wie_cozy(self):
        k = seite.kasten_html(COZY, {"bild": "bilder/cozy.jpg"})
        self.assertIn('<article class="termin" data-bis="2026-12-20">', k)
        self.assertIn('<img src="bilder/cozy.jpg" alt="Plakat COZY">', k)
        self.assertIn("<b>So 20.12.</b><span>16–21 Uhr</span>", k)
        self.assertIn("<h3>Cozy</h3>", k)
        self.assertIn('<p class="art">hosted by Alma∞Omega und Weltraum</p>', k)
        self.assertIn('<p class="zusatz">Bringt gerne was fürs Buffet mit! <b>Spenden 5–10–15 €</b></p>', k)
        self.assertIn("<summary>Mehr lesen</summary>", k)
        self.assertIn("<p>Absatz zwei.</p>", k)

    def test_leere_felder_weggelassen(self):
        k = seite.kasten_html(termin(art="", mehr_lesen=[], zusatz="", zusatz_fett=""), {"bild": "bilder/x.jpg"})
        self.assertNotIn('class="art"', k)
        self.assertNotIn("<details>", k)
        self.assertNotIn('class="zusatz"', k)

    def test_video_kasten(self):
        k = seite.kasten_html(COZY, {"video": "bilder/v.mp4", "poster": "bilder/v.jpg"})
        self.assertIn('<video data-ton src="bilder/v.mp4" poster="bilder/v.jpg" autoplay muted loop playsinline aria-label="Plakat COZY"></video>', k)
        self.assertNotIn("<img", k)

    def test_einsortiert_nach_datum(self):
        k = seite.kasten_html(termin(titel="Neu", datum="2026-12-15", bis="2026-12-15"), {"bild": "bilder/n.jpg"})
        html, ergebnis = seite.eintragen(BEISPIEL, k, "Neu", "2026-12-15")
        self.assertEqual(ergebnis, "neu")
        self.assertEqual(
            titel_in_aktuell(html),
            ["Klaus Armin Mertens", "108. Geburtstags-Salon", "Neu", "Jam mit Mouna und Jeff", "Cozy", "Boris Steinberg"],
        )
        seite.pruefen(html)

    def test_undatiert_bleibt_am_ende(self):
        k = seite.kasten_html(termin(titel="Später", datum="2027-02-01", bis="2027-02-01"), {"bild": "bilder/n.jpg"})
        html, _ = seite.eintragen(BEISPIEL, k, "Später", "2027-02-01")
        self.assertEqual(titel_in_aktuell(html)[-2:], ["Später", "Boris Steinberg"])

    def test_gleicher_titel_ersetzt(self):
        k = seite.kasten_html(termin(zeit="17–22 Uhr"), {"bild": "bilder/cozy2.jpg"})
        html, ergebnis = seite.eintragen(BEISPIEL, k, "Cozy", "2026-12-20")
        self.assertEqual(ergebnis, "ersetzt")
        self.assertEqual(titel_in_aktuell(html).count("Cozy"), 1)
        self.assertIn("17–22 Uhr", html)
        html2, ergebnis2 = seite.eintragen(html, k, "Cozy", "2026-12-20")
        self.assertEqual(ergebnis2, "ersetzt")
        self.assertEqual(html2, html)

    def test_ersetzt_mit_neuem_datum_neu_sortiert(self):
        k = seite.kasten_html(termin(datum="2026-12-10", bis="2026-12-10"), {"bild": "bilder/c.jpg"})
        html, _ = seite.eintragen(BEISPIEL, k, "Cozy", "2026-12-10")
        self.assertEqual(titel_in_aktuell(html)[2], "Cozy")

    def test_titelvergleich_locker(self):
        k = seite.kasten_html(termin(titel="COZY AF"), {"bild": "bilder/c.jpg"})
        _, ergebnis = seite.eintragen(BEISPIEL, k, "COZY AF", "2026-12-20")
        self.assertEqual(ergebnis, "neu")
        k = seite.kasten_html(termin(titel=" cozy "), {"bild": "bilder/c.jpg"})
        _, ergebnis = seite.eintragen(BEISPIEL, k, " cozy ", "2026-12-20")
        self.assertEqual(ergebnis, "ersetzt")

    def test_entfernen_eindeutig(self):
        html, treffer = seite.entfernen(BEISPIEL, "boris")
        self.assertEqual(treffer, ["Boris Steinberg"])
        self.assertNotIn("Boris Steinberg", titel_in_aktuell(html))
        seite.pruefen(html)

    def test_entfernen_mehrdeutig(self):
        k = seite.kasten_html(termin(titel="Jam am Sonntag"), {"bild": "bilder/c.jpg"})
        html, _ = seite.eintragen(BEISPIEL, k, "Jam am Sonntag", "2026-12-20")
        html2, treffer = seite.entfernen(html, "Jam")
        self.assertEqual(len(treffer), 2)
        self.assertEqual(html2, html)

    def test_entfernen_kein_treffer(self):
        html, treffer = seite.entfernen(BEISPIEL, "Gibtsnicht")
        self.assertEqual(treffer, [])
        self.assertEqual(html, BEISPIEL)

    def test_sonderzeichen_maskiert(self):
        t = termin(titel='A & <B> "C"', alt='Bild "x" <y>')
        k = seite.kasten_html(t, {"bild": "bilder/a.jpg"})
        self.assertIn("<h3>A &amp; &lt;B&gt; &quot;C&quot;</h3>", k)
        self.assertIn('alt="Bild &quot;x&quot; &lt;y&gt;"', k)
        html, _ = seite.eintragen(BEISPIEL, k, t["titel"], "2026-12-21")
        seite.pruefen(html)
        html2, _ = seite.eintragen(html, k, t["titel"], "2026-12-21")
        self.assertEqual(html2, html)

    def test_pruefen_findet_kaputtes(self):
        kaputt = BEISPIEL.replace("</article>", "", 1)
        with self.assertRaises(ValueError):
            seite.pruefen(kaputt)

    def test_pruefen_beispiel_ok(self):
        seite.pruefen(BEISPIEL)

    def test_quelle_ersetzt_trotz_anderem_titel(self):
        k = seite.kasten_html(termin(quelle_id="ABC"), {"bild": "bilder/c.jpg"})
        html, _ = seite.eintragen(BEISPIEL, k, "Cozy", "2026-12-20", quelle="ABC", heute="2026-12-11")
        self.assertIn('data-quelle="ABC"', html)
        k2 = seite.kasten_html(termin(titel="Cozy AF", quelle_id="ABC"), {"bild": "bilder/c.jpg"})
        html2, ergebnis = seite.eintragen(html, k2, "Cozy AF", "2026-12-20", quelle="ABC", heute="2026-12-11")
        self.assertEqual(ergebnis, "ersetzt")
        self.assertEqual([t for t in titel_in_aktuell(html2) if "Cozy" in t], ["Cozy AF"])

    def test_vergangener_gleicher_titel_nicht_ersetzt(self):
        k = seite.kasten_html(termin(titel="Klaus Armin Mertens", datum="2027-03-01", bis="2027-03-01"), {"bild": "bilder/k.jpg"})
        html, ergebnis = seite.eintragen(BEISPIEL, k, "Klaus Armin Mertens", "2027-03-01", heute="2026-12-11")
        self.assertEqual(ergebnis, "neu")
        self.assertEqual(titel_in_aktuell(html).count("Klaus Armin Mertens"), 2)

    def test_finde_ersatz_liefert_altes_datum(self):
        alt = seite.finde_ersatz(BEISPIEL, "Cozy", None, "2026-12-11")
        self.assertEqual(alt["bis"], "2026-12-20")
        self.assertIsNone(seite.finde_ersatz(BEISPIEL, "Klaus Armin Mertens", None, "2026-12-11"))

    def test_entfernen_exakt_gewinnt(self):
        k = seite.kasten_html(termin(titel="Cozy Weihnacht"), {"bild": "bilder/c.jpg"})
        html, _ = seite.eintragen(BEISPIEL, k, "Cozy Weihnacht", "2026-12-24")
        html2, treffer = seite.entfernen(html, "cozy")
        self.assertEqual(treffer, ["Cozy"])

    def test_entfernen_leer_tut_nichts(self):
        html, treffer = seite.entfernen(BEISPIEL, "  ")
        self.assertEqual((html, treffer), (BEISPIEL, []))


if __name__ == "__main__":
    unittest.main()

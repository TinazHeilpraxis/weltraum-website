import os
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import telegram  # noqa: E402

TINA, HENNING, FREMD = 111, 222, 999
ERLAUBT = {TINA, HENNING}
_uid = [0]


def nachricht(von=TINA, zeit=1000, text=None, caption=None, foto=False, video=None, gruppe=None, chat_typ="private", dokument=None):
    _uid[0] += 1
    m = {"message_id": _uid[0], "from": {"id": von}, "chat": {"id": von, "type": chat_typ}, "date": zeit}
    if text is not None:
        m["text"] = text
    if caption is not None:
        m["caption"] = caption
    if foto:
        m["photo"] = [{"file_id": "klein%d" % _uid[0], "file_size": 1000}, {"file_id": "gross%d" % _uid[0], "file_size": 90000}]
    if video is not None:
        m["video"] = {"file_id": "vid%d" % _uid[0], "file_size": video, "mime_type": "video/mp4"}
    if dokument:
        m["document"] = {"file_id": "dok%d" % _uid[0], "file_size": 5000, "mime_type": dokument}
    if gruppe:
        m["media_group_id"] = gruppe
    return {"update_id": 500 + _uid[0], "message": m}


class TestAuftraege(unittest.TestCase):
    def test_fremde_ignoriert(self):
        a = telegram.auftraege([nachricht(von=FREMD, foto=True, caption="Termin 1.1.")], ERLAUBT)
        self.assertEqual(a, [])

    def test_gruppenchat_ignoriert(self):
        a = telegram.auftraege([nachricht(foto=True, caption="x", chat_typ="group")], ERLAUBT)
        self.assertEqual(a, [])

    def test_bild_mit_beschriftung_ein_auftrag(self):
        a = telegram.auftraege([nachricht(foto=True, caption="Cozy am 20.12.")], ERLAUBT)
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0]["art"], "termin")
        self.assertEqual(a[0]["text"], "Cozy am 20.12.")
        self.assertEqual(a[0]["chat_id"], TINA)
        self.assertEqual(a[0]["medien"][0]["typ"], "bild")
        self.assertTrue(a[0]["medien"][0]["file_id"].startswith("gross"))

    def test_bild_und_text_getrennt_gruppiert(self):
        a = telegram.auftraege([nachricht(zeit=1000, foto=True), nachricht(zeit=1030, text="Cozy am 20.12.")], ERLAUBT)
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0]["text"], "Cozy am 20.12.")
        self.assertEqual(len(a[0]["update_ids"]), 2)

    def test_text_vor_bild_gruppiert(self):
        a = telegram.auftraege([nachricht(zeit=1000, text="Cozy am 20.12."), nachricht(zeit=1010, foto=True)], ERLAUBT)
        self.assertEqual(len(a), 1)
        self.assertEqual(a[0]["art"], "termin")

    def test_album_gruppiert(self):
        a = telegram.auftraege([nachricht(foto=True, caption="x", gruppe="g1"), nachricht(foto=True, gruppe="g1")], ERLAUBT)
        self.assertEqual(len(a), 1)
        self.assertEqual(len(a[0]["medien"]), 2)

    def test_zwei_beitraege_getrennt(self):
        a = telegram.auftraege([
            nachricht(zeit=1000, foto=True, caption="A am 1.1."),
            nachricht(zeit=1010, foto=True, caption="B am 2.2."),
        ], ERLAUBT)
        self.assertEqual([x["text"] for x in a], ["A am 1.1.", "B am 2.2."])

    def test_lange_pause_trennt(self):
        a = telegram.auftraege([nachricht(zeit=1000, foto=True), nachricht(zeit=5000, text="spät")], ERLAUBT)
        self.assertEqual(len(a), 2)

    def test_zwei_absender_getrennt(self):
        a = telegram.auftraege([nachricht(von=TINA, zeit=1000, foto=True), nachricht(von=HENNING, zeit=1001, text="Text")], ERLAUBT)
        self.assertEqual(len(a), 2)

    def test_weg_befehl(self):
        a = telegram.auftraege([nachricht(text="Weg: Boris ")], ERLAUBT)
        self.assertEqual((a[0]["art"], a[0]["text"]), ("weg", "Boris"))

    def test_start_und_plaudern_unklar(self):
        a = telegram.auftraege([nachricht(zeit=1000, text="/start"), nachricht(zeit=9000, text="hallo")], ERLAUBT)
        self.assertEqual([x["art"] for x in a], ["unklar", "unklar"])

    def test_video_zu_gross(self):
        a = telegram.auftraege([nachricht(video=25_000_000, caption="x")], ERLAUBT)
        self.assertEqual(a[0]["medien"][0]["typ"], "video")
        self.assertTrue(a[0]["medien"][0]["zu_gross"])

    def test_video_klein_ok(self):
        a = telegram.auftraege([nachricht(video=6_000_000, caption="x")], ERLAUBT)
        self.assertFalse(a[0]["medien"][0]["zu_gross"])

    def test_bild_als_datei(self):
        a = telegram.auftraege([nachricht(dokument="image/png", caption="x")], ERLAUBT)
        self.assertEqual(a[0]["medien"][0]["typ"], "bild")

    def test_erlaubte_ids_lesen(self):
        self.assertEqual(telegram.erlaubte_ids("111, 222"), {111, 222})
        self.assertEqual(telegram.erlaubte_ids(""), set())


if __name__ == "__main__":
    unittest.main()

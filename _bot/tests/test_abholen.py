import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import abholen  # noqa: E402


class FakeApi:
    def __init__(self, updates):
        self.updates = updates
        self.aufrufe = []

    def __call__(self, methode, **params):
        self.aufrufe.append((methode, params))
        return self.updates if "offset" not in params else []


def foto(uid, von=111, caption="Cozy 20.12."):
    return {"update_id": uid, "message": {"message_id": uid, "from": {"id": von}, "chat": {"id": von, "type": "private"},
                                          "date": 1000, "caption": caption,
                                          "photo": [{"file_id": "f%d" % uid, "file_size": 10}]}}


class TestAbholen(unittest.TestCase):
    def lauf(self, updates, *argv):
        api = FakeApi(updates)
        geladen = []

        def lade(file_id, ziel):
            geladen.append(file_id)
            open(ziel + ".jpg", "w").close()
            return ziel + ".jpg"

        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, redirect_stdout(out):
            code = abholen.main([d] + list(argv), api=api, lade=lade, erlaubt={111})
            daten = None
            if os.path.exists(os.path.join(d, "auftraege.json")):
                with open(os.path.join(d, "auftraege.json")) as f:
                    daten = json.load(f)
        return code, out.getvalue(), api, geladen, daten

    def test_nichts(self):
        code, out, api, _, daten = self.lauf([])
        self.assertEqual((code, out.strip()), (0, "NICHTS"))
        self.assertIsNone(daten)

    def test_nur_fremde_werden_bestaetigt(self):
        code, out, api, _, _ = self.lauf([foto(7, von=999)])
        self.assertEqual(out.strip(), "NICHTS")
        self.assertIn(("getUpdates", {"offset": 8, "timeout": 0}), api.aufrufe)

    def test_auftrag_mit_download(self):
        code, out, api, geladen, daten = self.lauf([foto(7)])
        self.assertEqual(code, 0)
        self.assertEqual(geladen, ["f7"])
        self.assertEqual(daten["letzte_update_id"], 7)
        self.assertTrue(daten["auftraege"][0]["medien"][0]["pfad"].endswith(".jpg"))
        self.assertFalse(any("offset" in p for _, p in api.aufrufe))

    def test_zu_gross_nicht_geladen(self):
        u = foto(7)
        u["message"]["photo"][0]["file_size"] = 30_000_000
        _, _, _, geladen, daten = self.lauf([u])
        self.assertEqual(geladen, [])
        self.assertNotIn("pfad", daten["auftraege"][0]["medien"][0])

    def test_bestaetigen(self):
        api = FakeApi([])
        with redirect_stdout(io.StringIO()):
            abholen.main(["--bestaetigen", "41"], api=api)
        self.assertEqual(api.aufrufe, [("getUpdates", {"offset": 42, "timeout": 0})])

    def test_leere_ids_ist_fehler(self):
        api = FakeApi([foto(7)])
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            abholen.main(["/tmp/x"], api=api, lade=None, erlaubt=set())
        self.assertEqual(api.aufrufe, [])

    def test_downloadfehler_pro_auftrag(self):
        api = FakeApi([foto(7), foto(9, caption="B 1.1.")])
        api.updates[1]["message"]["date"] = 9000

        def lade(file_id, ziel):
            if file_id == "f7":
                raise RuntimeError("file is too big")
            open(ziel + ".jpg", "w").close()
            return ziel + ".jpg"

        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            abholen.main([d], api=api, lade=lade, erlaubt={111})
            with open(os.path.join(d, "auftraege.json")) as f:
                daten = json.load(f)
        m1, m2 = daten["auftraege"][0]["medien"][0], daten["auftraege"][1]["medien"][0]
        self.assertIn("too big", m1["fehler"])
        self.assertNotIn("pfad", m1)
        self.assertIn("pfad", m2)

    def test_quelle_id_mitgegeben(self):
        u = foto(7)
        u["message"]["photo"][0]["file_unique_id"] = "UNI7"
        _, _, _, _, daten = self.lauf([u])
        self.assertEqual(daten["auftraege"][0]["medien"][0]["quelle_id"], "UNI7")


if __name__ == "__main__":
    unittest.main()

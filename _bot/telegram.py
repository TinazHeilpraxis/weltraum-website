"""Telegram Bot API: abholen, sortieren, herunterladen, senden.

Der Schlüssel kommt nur aus der Umgebungsvariable TELEGRAM_TOKEN und
wird nie ausgegeben.
"""
import json
import os
import urllib.parse
import urllib.request
import uuid

MAX_BYTES = 20_000_000
PAUSE = 600  # Sekunden; längerer Abstand = neuer Beitrag


def erlaubte_ids(text):
    return {int(x) for x in (text or "").replace(" ", "").split(",") if x}


def _medium(m):
    if m.get("photo"):
        p = max(m["photo"], key=lambda x: x.get("file_size", 0))
        return {"file_id": p["file_id"], "typ": "bild", "groesse": p.get("file_size", 0),
                "quelle_id": p.get("file_unique_id")}
    for feld in ("video", "animation"):
        if m.get(feld):
            v = m[feld]
            return {"file_id": v["file_id"], "typ": "video", "groesse": v.get("file_size", 0),
                    "quelle_id": v.get("file_unique_id")}
    d = m.get("document")
    if d:
        mime = d.get("mime_type", "")
        if mime.startswith("image/"):
            return {"file_id": d["file_id"], "typ": "bild", "groesse": d.get("file_size", 0),
                    "quelle_id": d.get("file_unique_id")}
        if mime.startswith("video/"):
            return {"file_id": d["file_id"], "typ": "video", "groesse": d.get("file_size", 0),
                    "quelle_id": d.get("file_unique_id")}
    return None


def auftraege(updates, erlaubt):
    nachrichten = []
    for u in updates:
        m = u.get("message")
        if not m or m.get("chat", {}).get("type") != "private":
            continue
        if m.get("from", {}).get("id") not in erlaubt:
            continue
        nachrichten.append((m["from"]["id"], m["date"], u["update_id"], m))
    nachrichten.sort(key=lambda x: (x[0], x[1], x[2]))

    fertig = []
    lauf = {}  # Absender -> laufender Auftrag
    for von, zeit, uid, m in nachrichten:
        text = (m.get("text") or m.get("caption") or "").strip()
        medium = _medium(m)
        if medium:
            medium["zu_gross"] = medium["groesse"] > MAX_BYTES
        akt = lauf.get(von)

        if text.lower().startswith("weg:") and not medium:
            if akt:
                fertig.append(lauf.pop(von))
            fertig.append({"art": "weg", "chat_id": m["chat"]["id"], "text": text[4:].strip(),
                           "medien": [], "update_ids": [uid]})
            continue

        neu = (
            akt is None
            or zeit - akt["_zeit"] > PAUSE
            or (akt["medien"] and akt["text"] and not (m.get("media_group_id") and m.get("media_group_id") == akt["_gruppe"]))
        )
        if neu:
            if akt:
                fertig.append(lauf.pop(von))
            akt = lauf[von] = {"art": "unklar", "chat_id": m["chat"]["id"], "text": "", "medien": [],
                               "update_ids": [], "_zeit": zeit, "_gruppe": m.get("media_group_id")}
        akt["update_ids"].append(uid)
        akt["_zeit"] = zeit
        if text:
            akt["text"] = (akt["text"] + "\n\n" + text).strip()
        if medium:
            akt["medien"].append(medium)
            akt["art"] = "termin"
            akt["_gruppe"] = akt["_gruppe"] or m.get("media_group_id")
    fertig += lauf.values()

    for a in fertig:
        a.pop("_zeit", None)
        a.pop("_gruppe", None)
    fertig.sort(key=lambda a: min(a["update_ids"]))
    return fertig


# ---- Netz -----------------------------------------------------------------

def _url(methode):
    return "https://api.telegram.org/bot%s/%s" % (os.environ["TELEGRAM_TOKEN"], methode)


def api(methode, **params):
    daten = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (list, dict)) else v
                                    for k, v in params.items()}).encode()
    with urllib.request.urlopen(_url(methode), data=daten, timeout=60) as r:
        antwort = json.load(r)
    if not antwort.get("ok"):
        raise RuntimeError("Telegram %s: %s" % (methode, antwort.get("description")))
    return antwort["result"]


def herunterladen(file_id, ziel):
    info = api("getFile", file_id=file_id)
    url = "https://api.telegram.org/file/bot%s/%s" % (os.environ["TELEGRAM_TOKEN"], info["file_path"])
    endung = os.path.splitext(info["file_path"])[1] or ".bin"
    pfad = ziel + endung
    with urllib.request.urlopen(url, timeout=120) as r, open(pfad, "wb") as f:
        f.write(r.read())
    return pfad


def senden_text(chat_id, text):
    return api("sendMessage", chat_id=chat_id, text=text, disable_web_page_preview="true")


def senden_datei(chat_id, pfad, beschriftung=""):
    grenze = uuid.uuid4().hex
    teile = []
    for name, wert in (("chat_id", str(chat_id)), ("caption", beschriftung)):
        teile.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                      % (grenze, name, wert)).encode())
    with open(pfad, "rb") as f:
        inhalt = f.read()
    teile.append(('--%s\r\nContent-Disposition: form-data; name="document"; filename="%s"\r\n'
                  'Content-Type: application/octet-stream\r\n\r\n' % (grenze, os.path.basename(pfad))).encode())
    teile.append(inhalt + b"\r\n")
    teile.append(("--%s--\r\n" % grenze).encode())
    req = urllib.request.Request(_url("sendDocument"), data=b"".join(teile),
                                 headers={"Content-Type": "multipart/form-data; boundary=%s" % grenze})
    with urllib.request.urlopen(req, timeout=120) as r:
        antwort = json.load(r)
    if not antwort.get("ok"):
        raise RuntimeError("Telegram sendDocument: %s" % antwort.get("description"))
    return antwort["result"]

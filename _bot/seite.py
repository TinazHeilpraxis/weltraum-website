"""Terminkästen in AKTUELL von index.html einfügen, ersetzen, entfernen."""
import datetime
import html as htmlmod
import re
from html.parser import HTMLParser

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
ARTIKEL = re.compile(r'      <article class="termin".*?</article>\n', re.S)
DATIERT = re.compile(r"<b>(%s) \d" % "|".join(WOCHENTAGE))


def e(text):
    return htmlmod.escape(text or "", quote=True)


def wochentag(datum):
    return WOCHENTAGE[datetime.date.fromisoformat(datum).weekday()]


def kasten_html(t, medien):
    d = datetime.date.fromisoformat(t["datum"])
    quelle = ' data-quelle="%s"' % e(t["quelle_id"]) if t.get("quelle_id") else ""
    z = ['      <article class="termin" data-bis="%s"%s>' % (e(t["bis"]), quelle)]
    if "video" in medien:
        z.append('        <video data-ton src="%s" poster="%s" autoplay muted loop playsinline aria-label="%s"></video>'
                 % (e(medien["video"]), e(medien["poster"]), e(t["alt"])))
    else:
        z.append('        <img src="%s" alt="%s">' % (e(medien["bild"]), e(t["alt"])))
    z.append('        <div class="termin-text">')
    z.append('          <div class="datum"><b>%s %d.%d.</b><span>%s</span></div>'
             % (wochentag(t["datum"]), d.day, d.month, e(t.get("zeit"))))
    z.append("          <h3>%s</h3>" % e(t["titel"]))
    if t.get("art"):
        z.append('          <p class="art">%s</p>' % e(t["art"]))
    for u in t.get("unter") or []:
        z.append('          <p class="unter">%s</p>' % e(u))
    zusatz = e(t.get("zusatz"))
    if t.get("zusatz_fett"):
        zusatz = (zusatz + " " if zusatz else "") + "<b>%s</b>" % e(t["zusatz_fett"])
    if zusatz:
        z.append('          <p class="zusatz">%s</p>' % zusatz)
    if t.get("mehr_lesen"):
        z += ["          <details>", "            <summary>Mehr lesen</summary>", '            <div class="fliess">']
        z += ["              <p>%s</p>" % e(p) for p in t["mehr_lesen"]]
        z += ["            </div>", "          </details>"]
    z += ["        </div>", "      </article>"]
    return "\n".join(z) + "\n"


def _norm(titel):
    return " ".join(htmlmod.unescape(titel).split()).casefold()


def _bereich(html):
    a = html.index('<section id="aktuell"')
    ende = html.index("</section>", a)
    innen_ende = html.rindex("    </div>", a, ende)
    return a, innen_ende


def _kaesten(html):
    a, ende = _bereich(html)
    out = []
    for m in ARTIKEL.finditer(html, a, ende):
        k = m.group(0)
        titel = htmlmod.unescape(re.search(r"<h3>(.*?)</h3>", k).group(1))
        bis = re.search(r'data-bis="([^"]*)"', k).group(1)
        q = re.search(r'data-quelle="([^"]*)"', k)
        out.append({"start": m.start(), "ende": m.end(), "titel": titel, "bis": bis,
                    "quelle": htmlmod.unescape(q.group(1)) if q else None, "datiert": bool(DATIERT.search(k))})
    return out


def finde_ersatz(html, titel, quelle=None, heute=None):
    """Kasten, den ein neuer Beitrag ersetzt: gleiche Telegram-Quelle, sonst
    gleicher Titel bei einem Termin, der noch nicht vorbei ist."""
    kaesten = _kaesten(html)
    if quelle:
        for k in kaesten:
            if k["quelle"] == quelle:
                return k
    for k in kaesten:
        if _norm(k["titel"]) == _norm(titel) and (heute is None or k["bis"] >= heute):
            return k
    return None


def eintragen(html, kasten, titel, bis, quelle=None, heute=None):
    ergebnis = "neu"
    alt = finde_ersatz(html, titel, quelle, heute)
    if alt:
        html = html[:alt["start"]] + html[alt["ende"]:]
        ergebnis = "ersetzt"
    pos = None
    for k in _kaesten(html):
        if (k["datiert"] and k["bis"] > bis) or not k["datiert"]:
            pos = k["start"]
            break
    if pos is None:
        pos = _bereich(html)[1]
    return html[:pos] + kasten + html[pos:], ergebnis


def entfernen(html, titel):
    if not _norm(titel):
        return html, []
    kaesten = _kaesten(html)
    treffer = [k for k in kaesten if _norm(titel) == _norm(k["titel"])] or \
        [k for k in kaesten if _norm(titel) in _norm(k["titel"])]
    if len(treffer) != 1:
        return html, [k["titel"] for k in treffer]
    k = treffer[0]
    return html[:k["start"]] + html[k["ende"]:], [k["titel"]]


class _Pruefer(HTMLParser):
    PAARE = {"article", "div", "details", "section", "p", "main", "summary", "video"}

    def __init__(self):
        super().__init__()
        self.stapel = []

    def handle_starttag(self, tag, attrs):
        if tag in self.PAARE:
            self.stapel.append((tag, self.getpos()))

    def handle_endtag(self, tag):
        if tag in self.PAARE:
            if not self.stapel or self.stapel[-1][0] != tag:
                raise ValueError("Unerwartetes </%s> in Zeile %d" % (tag, self.getpos()[0]))
            self.stapel.pop()


def pruefen(html):
    if '<section id="aktuell"' not in html:
        raise ValueError("Abschnitt AKTUELL fehlt")
    p = _Pruefer()
    p.feed(html)
    p.close()
    if p.stapel:
        tag, (zeile, _) = p.stapel[-1]
        raise ValueError("<%s> aus Zeile %d nicht geschlossen" % (tag, zeile))

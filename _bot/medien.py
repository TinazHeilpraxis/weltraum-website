"""Flyer-Bilder und -Videos für Webseite und Instagram umbauen.

Braucht ImageMagick (convert) und ffmpeg/ffprobe; in der Cloud per
Setup-Skript installiert.
"""
import os
import re
import subprocess

INSTA_B, INSTA_H = 1080, 1350


def _lauf(*befehl):
    subprocess.run(list(befehl), check=True, capture_output=True)


def dateiname(titel, datum):
    s = titel.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40].strip("-") or "termin"
    return "%s-%s" % (s, datum)


def web_bild(quelle, ziel_jpg):
    _lauf("convert", quelle + "[0]", "-auto-orient", "-background", "white", "-flatten",
          "-resize", "1280x>", "-strip", "-quality", "85", ziel_jpg)


def insta_bild(quelle, ziel_jpg):
    groesse = "%dx%d" % (INSTA_B, INSTA_H)
    _lauf("convert", quelle + "[0]", "-auto-orient", "-background", "white", "-flatten",
          "(", "-clone", "0", "-resize", groesse + "^", "-gravity", "center", "-extent", groesse,
          "-blur", "0x25", "-modulate", "80", ")",
          "(", "-clone", "0", "-resize", groesse, ")",
          "-delete", "0", "-gravity", "center", "-composite", "-strip", "-quality", "90", ziel_jpg)


def web_video(quelle, ziel_mp4, ziel_poster_jpg):
    _lauf("ffmpeg", "-y", "-loglevel", "error", "-i", quelle,
          "-vf", "scale=-2:'min(1280,ih)'", "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", ziel_mp4)
    _lauf("ffmpeg", "-y", "-loglevel", "error", "-ss", str(min(1.0, _dauer(ziel_mp4) / 2)), "-i", ziel_mp4,
          "-frames:v", "1", "-q:v", "3", ziel_poster_jpg)


def insta_video(quelle, ziel_mp4):
    filter_ = ("[0:v]scale={b}:{h}:force_original_aspect_ratio=increase,crop={b}:{h},boxblur=20:2[hg];"
               "[0:v]scale={b}:{h}:force_original_aspect_ratio=decrease[vg];"
               "[hg][vg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p[v]").format(b=INSTA_B, h=INSTA_H)
    _lauf("ffmpeg", "-y", "-loglevel", "error", "-i", quelle, "-filter_complex", filter_,
          "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", "22", "-preset", "veryfast",
          "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", ziel_mp4)


def _dauer(pfad):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", pfad],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def standbilder(quelle, ordner, anzahl=6):
    os.makedirs(ordner, exist_ok=True)
    dauer = _dauer(quelle)
    bilder = []
    for i in range(anzahl):
        ziel = os.path.join(ordner, "bild-%d.jpg" % (i + 1))
        _lauf("ffmpeg", "-y", "-loglevel", "error", "-ss", "%.2f" % (dauer * (i + 0.5) / anzahl), "-i", quelle,
              "-frames:v", "1", "-q:v", "3", ziel)
        bilder.append(ziel)
    return bilder

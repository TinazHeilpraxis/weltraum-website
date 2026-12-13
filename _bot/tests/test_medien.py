import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import medien  # noqa: E402

WERKZEUGE = bool(shutil.which("convert") and shutil.which("ffmpeg") and shutil.which("identify"))


def masse(pfad):
    out = subprocess.run(["identify", "-format", "%w %h", pfad + "[0]"], capture_output=True, text=True, check=True).stdout
    return tuple(int(x) for x in out.split())


def video_masse(pfad):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", pfad], capture_output=True, text=True, check=True).stdout
    return tuple(int(x) for x in out.strip().split(","))


class TestDateiname(unittest.TestCase):
    def test_dateiname(self):
        self.assertEqual(medien.dateiname("Cozy AF!", "2026-12-20"), "cozy-af-2026-12-20")
        self.assertEqual(medien.dateiname("Glühwein & Groß", "2026-12-20"), "gluehwein-gross-2026-12-20")
        self.assertEqual(medien.dateiname("✨", "2026-12-20"), "termin-2026-12-20")
        self.assertLessEqual(len(medien.dateiname("x" * 200, "2026-12-20")), 52)


@unittest.skipUnless(WERKZEUGE, "ImageMagick/ffmpeg fehlen (nur in der Cloud)")
class TestMedien(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.flyer = os.path.join(self.d, "flyer.png")
        subprocess.run(["convert", "-size", "1240x1748", "gradient:orange-navy", self.flyer], check=True)
        self.video = os.path.join(self.d, "v.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1174x1762:rate=25:duration=3",
                        "-pix_fmt", "yuv420p", self.video], check=True)

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_web_bild_max_breite(self):
        ziel = os.path.join(self.d, "web.jpg")
        medien.web_bild(self.flyer, ziel)
        self.assertEqual(masse(ziel)[0], 1240)
        gross = os.path.join(self.d, "gross.png")
        subprocess.run(["convert", "-size", "3000x2000", "xc:red", gross], check=True)
        medien.web_bild(gross, ziel)
        self.assertEqual(masse(ziel), (1280, 853))

    def test_insta_bild_masse(self):
        ziel = os.path.join(self.d, "insta.jpg")
        medien.insta_bild(self.flyer, ziel)
        self.assertEqual(masse(ziel), (1080, 1350))

    def test_video_poster_entsteht(self):
        mp4, jpg = os.path.join(self.d, "w.mp4"), os.path.join(self.d, "w.jpg")
        medien.web_video(self.video, mp4, jpg)
        self.assertTrue(os.path.getsize(mp4) > 0)
        self.assertEqual(masse(jpg)[1], 1280)
        self.assertEqual(video_masse(mp4)[1], 1280)

    def test_insta_video_masse(self):
        ziel = os.path.join(self.d, "reel.mp4")
        medien.insta_video(self.video, ziel)
        self.assertEqual(video_masse(ziel), (1080, 1350))

    def test_standbilder(self):
        bilder = medien.standbilder(self.video, os.path.join(self.d, "fr"), anzahl=4)
        self.assertEqual(len(bilder), 4)
        self.assertTrue(all(os.path.exists(b) for b in bilder))


if __name__ == "__main__":
    unittest.main()

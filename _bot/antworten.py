"""Eine kurze Textantwort an Tina/Henning schicken.

  python3 _bot/antworten.py <chat_id> "<Text>"
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main(argv, tg=None):
    if tg is None:
        import telegram as tg
    tg.senden_text(int(argv[0]), argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])

"""Sandbox entrypoint for predicted-stocks-week-01.

The grading sandbox is offline and takes no secrets: the only scored
artifact is PREDICTED.json, the bind-by-receipt file linking this entry
to the fresh predicted.gg agent. Copy it byte-for-byte to /output.
The live trading bot (bot.py) runs on the entrant's own machine.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "PREDICTED.json")
    if not os.path.exists(source):
        source = "/bot/PREDICTED.json"
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(source, "/output/PREDICTED.json")


if __name__ == "__main__":
    main()

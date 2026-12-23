"""Offline sandbox entry point.

Copies the bundled PREDICTED.json to the output directory so the
runner can collect it after execution.
"""

from pathlib import Path
import shutil


def locate_prediction() -> Path:
    """Return the first available PREDICTED.json location."""
    beside_this_file = Path(__file__).resolve().parent / "PREDICTED.json"
    fallback = Path("/bot/PREDICTED.json")

    for candidate in (beside_this_file, fallback):
        if candidate.is_file():
            return candidate

    raise FileNotFoundError(
        "PREDICTED.json was not found next to main.py or at /bot/PREDICTED.json"
    )


def main() -> None:
    source = locate_prediction()
    output_dir = Path("/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output_dir / "PREDICTED.json")


if __name__ == "__main__":
    main()

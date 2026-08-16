

from pathlib import Path
from app.services.utils import extract_text_from_pdf

PYQ_FILE = Path("notebook/PYQ.pdf")


def test_extract():
    if PYQ_FILE.exists():
        text = extract_text_from_pdf(PYQ_FILE)
        assert len(text) > 0


if __name__ == "__main__":
    test_extract()
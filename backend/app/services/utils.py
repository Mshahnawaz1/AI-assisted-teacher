from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import BinaryIO, Union

from fastapi import UploadFile
from pypdf import PdfReader


def extract_text_from_pdf(
    file: Union[UploadFile, BinaryIO, io.BytesIO, bytes, str, Path]
) -> str:
    if hasattr(file, "file"):
        if hasattr(file.file, "seek"):
            file.file.seek(0)
        reader = PdfReader(file.file)
    elif isinstance(file, (str, Path)):
        reader = PdfReader(str(file))
    elif isinstance(file, bytes):
        reader = PdfReader(io.BytesIO(file))
    else:
        if hasattr(file, "seek"):
            file.seek(0)
        reader = PdfReader(file)

    if not reader.pages:
        raise ValueError("PDF has no pages.")

    pages: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        pages.append(text.strip())

    full_text = "\f".join(pages).strip()
    if not full_text:
        raise ValueError("No extractable text found in the PDF.")

    return full_text


def fix_json(s: str) -> str:
    return re.sub(r",\s*([\]}])", r"\1", s)


def extract_json(text: str) -> dict:
    try:
        return json.loads(fix_json(text.strip()))
    except json.JSONDecodeError:
        pass
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        return json.loads(fix_json(m.group(1)))
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        return json.loads(fix_json(m.group(0)))
    raise ValueError(f"No JSON object found in LLM output: {text!r}")

"""
Test if the api keys are loaded and llm is working
Run:
uv run pytest tests/test_llm.py -s

"""


import pytest
from app.core.llm import  get_llm

PROMPT = "What is AI? Answer in less than 30 words."

def test_llm():
    llm = get_llm()
    res = llm.invoke(PROMPT)
    print("\nLLM Response:", res.content)
    assert res.content is not None

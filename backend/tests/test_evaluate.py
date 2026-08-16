"""
Test the evaluator and json extractor
Run: 
uv run pytest tests/test_evaluate.py -s
"""


import yaml
from pathlib import Path
from app.services.evaluator import _run_evaluation
from app.services.utils import extract_json

def get_first_test_data():
    yaml_path = Path(__file__).parent / "test_data.yml"
    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["Evaluator_data"][0]

def test_evaluation():
    test_data = get_first_test_data()
    result = _run_evaluation(
        question=test_data["question"],
        reference_answer=test_data["reference_answer"],
        student_answer=test_data["student_answer"],
    )
    print(f"Result of evaluation is: {result}")
    assert result is not None
    assert isinstance(result.score, float)
    assert 0.0 <= result.score <= 10.0
    assert isinstance(result.explanation, str)
    assert len(result.explanation) > 0

def test_json_extract():
    # Test that _extract_json can correctly parse a JSON block from a markdown-formatted LLM response
    json_data = '''```json
{
  "score": 9.5,
  "explanation": "Great job.",
  "correct_concepts": ["concept A"],
  "missing_concepts": [],
  "incorrect_concepts": []
}
```'''
    result = extract_json(json_data)
    assert result["score"] == 9.5
    assert result["explanation"] == "Great job."
    assert "concept A" in result["correct_concepts"]

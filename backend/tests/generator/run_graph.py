"""
Run : 
uv run python tests/generator/run_graph.py
"""

import json
import sys
from pathlib import Path
from pprint import pprint

# Ensure project root is in sys.path for direct script execution
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.generator import graph
from app.services.pdf import extract_text_from_pdf

PDF_PATH = Path("notebook/PYQ.pdf")


def main():
    if PDF_PATH.exists():
        print(f"Reading PDF from {PDF_PATH}...")
        paper_text = extract_text_from_pdf(PDF_PATH)
        print(f"Extracted {len(paper_text)} characters of text.\n")
    else:
        print("notebook/PYQ.pdf not found, using sample paper text...")
        paper_text = (
            "1. Define velocity and give its SI unit. (2 marks)\n"
            "2. State Newton's second law of motion. (3 marks)\n"
            "3. Calculate the acceleration of a 1000 kg car with net force 2000 N. (3 marks)"
        )

    initial_state = {
        "paper_text": paper_text,
        "topic": "",
        "count": 2,
        "difficulty": "medium",
        "extracted_questions": [],
        "pattern_report": None,
        "raw_questions": [],
        "answered_questions": [],
        "retries": 0,
    }

    print("=" * 60)
    print("STARTING GRAPH EXECUTION (NODE BY NODE)")
    print("=" * 60)

    for output in graph.stream(initial_state):
        for node_name, node_state in output.items():
            print(f"\n{'#' * 20} NODE: {node_name} {'#' * 20}")
            
            if node_name == "extract_questions":
                extracted = node_state.get("extracted_questions", [])
                print(f"Extracted {len(extracted)} question(s):")
                for i, q in enumerate(extracted, 1):
                    print(f"  {i}. [{q.topic} | {q.question_type} | {q.marks} marks | {q.difficulty}]")
                    print(f"     Q: {q.question}")

            elif node_name == "analyze_patterns":
                report = node_state.get("pattern_report")
                if report:
                    print("Pattern Report Summary:")
                    print(f"  Summary: {report.summary}")
                    print(f"  Dominant Types: {report.dominant_question_types}")
                    print(f"  Difficulty Distribution: {report.difficulty_distribution}")
                    print("  Recurring Topics:")
                    for t in report.recurring_topics:
                        print(f"    - {t.topic} (freq: {t.frequency}, types: {t.common_question_types})")

            elif node_name == "generate_questions":
                raw = node_state.get("raw_questions", [])
                print(f"Generated {len(raw)} raw question(s):")
                for i, q in enumerate(raw, 1):
                    print(f"  {i}. [{q.topic} | {q.question_type} | {q.difficulty}]")
                    print(f"     Q: {q.question}")

            elif node_name == "assign_answers":
                answered = node_state.get("answered_questions", [])
                print(f"Answered {len(answered)} question(s) (retries: {node_state.get('retries')}):")
                for i, q in enumerate(answered, 1):
                    print(f"  {i}. [{q.topic} | {q.marks} marks | {q.difficulty}]")
                    print(f"     Q: {q.question}")
                    print(f"     A: {q.answer}")
                    if q.marking_notes:
                        print(f"     Notes: {q.marking_notes}")

            else:
                print(f"Node output keys: {list(node_state.keys())}")
                pprint(node_state)

    print("\n" + "=" * 60)
    print("GRAPH EXECUTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()

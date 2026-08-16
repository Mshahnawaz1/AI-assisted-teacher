Steps taken to complete the assignment.
- Give the assignment to claude and generate the tasks in organized format. 
- Give instructions and plan the tech stacks and 

Issues:
The LLM output is not consistent, as it is free model
The code generation is not very good with free models in antigravity so have a lot of back and forth talk with llm to make things right.



Why?

- RapidOCR: Best for embedded systems, Docker containers, and serverless environments due to its pure Python nature and lack of external binary requirements.
- Fastapi : for faster prototype


Be ready to discuss: architecture, data flow, model/API selection, prompting/evaluation strategy, security considerations, edge cases, testing approach, and how the solution could scale to production.


 ### Pipeline (as in the reference notebook, adapted for FastAPI)                                                                                                                                                                                          
    Upload (PDF/PNG/JPG)                                                                                                          
      → format guard + 20 MB cap                                                                                                  
      → RapidOCR  (PDF rendered @150dpi via PyMuPDF; images passed directly)
      → proportional word-box estimation per OCR line
      → pyspellchecker  (skips ALL-CAPS / digits / single chars / non-alpha)
      → annotations:  PDF → native PyMuPDF highlight  |  image → PIL red rect
      → AnalyzeResponse: errors list + base64-encoded annotated document


1. 
{
  "question": "What is photosynthesis?",
  "reference_answer": "Photosynthesis is the process by which plants converts sunlight into energy by breaking down glucose and water molecule.",
  "student_answer": "Plant use this to make energy"
}

``` Python
{ 
  "score": 2,
  "explanation": "The student's answer is extremely vague and does not define photosynthesis. It only vaguely states that plants use it to make energy, missing key components such as sunlight, water, carbon dioxide, and glucose. The answer fails to address what photosynthesis actually is as a process.",
  "correct_concepts": [
    "plants use it to make energy"
  ],
  "missing_concepts": [
    "sunlight",
    "water",
    "carbon dioxide",
    "glucose",
    "oxygen",
    "the process itself"
  ],
  "incorrect_concepts": []
}
```
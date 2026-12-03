from essay_feedback_graph import run_essay_feedback

result = run_essay_feedback(
    essay="Paste the complete essay here.",
    topic="Should schools ban smartphones?"
)

print(result["final_feedback"])
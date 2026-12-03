# =============================================================================
# Essay Feedback Graph -- A LangGraph Parallel-Workflow Project
# =============================================================================
#
# WHAT THIS DOES:
# A student pastes an essay and its topic. The system runs 3 specialist
# reviewers in PARALLEL (grammar & clarity, structure & flow, argument
# strength), then a decision node reads all three reports and decides whether
# the essay needs a LIGHT POLISH or a MAJOR REVISION, and routes to the
# matching final output node.
#
# LANGGRAPH CONCEPTS COVERED:
# 1. State Management (Pydantic) -- essay and topic flow through the graph
# 2. Nodes -- each function does one clear job
# 3. Parallel Execution -- 3 specialist nodes run at the same time
# 4. Fan-in -- waiting for all 3 reports before deciding
# 5. Conditional Edges -- routing to polish vs revision plan
# 6. Graph Compilation -- turning the graph definition into a runnable app
#
# GRAPH STRUCTURE:
#
#   START
#     |
#   understand_essay
#     |
#     +---> check_grammar_and_clarity ---+
#     |                                  |
#     +---> check_structure_and_flow ----+---> decide_revision_level
#     |                                  |           |
#     +---> check_argument_strength -----+      (conditional)
#                                              /            \
#                                        polish?          revision?
#                                           |                 |
#                              essay_polish_suggestions  essay_revision_plan
#                                           |                 |
#                                          END               END
#
# HOW TO RUN:
#   python essay_feedback_graph.py
#
# DEPENDENCIES (see requirements.txt):
#   langgraph, langchain-openai, python-dotenv, pydantic
#
# =============================================================================

import sys
import operator
import json
from typing import Annotated

from dotenv import load_dotenv
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()


class EssayState(BaseModel):
    essay: str = ""
    topic: str = ""
    essay_overview: str = ""
    grammar_feedback: str = ""
    structure_feedback: str = ""
    argument_feedback: str = ""
    needs_major_revision: bool = False
    decision_reason: str = ""
    final_feedback: str = ""
    messages: Annotated[list, operator.add] = []


llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0.7)


def understand_essay(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are an experienced writing teacher. "
        f"A student submitted an essay on the topic: '{state.topic}'.\n\n"
        f"ESSAY:\n{state.essay}\n\n"
        f"In 2-3 sentences, state the essay type (argumentative, expository, narrative, etc.), "
        f"summarize its main point, and say whether it stays on topic. "
        f"Then give a rough length on a new line like: Length: SHORT / MEDIUM / LONG"
    )
    return {
        "essay_overview": response.content,
        "messages": [f"[understand_essay] {response.content}"]
    }


def check_grammar_and_clarity(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are a meticulous copy editor. Topic: '{state.topic}'.\n\n"
        f"ESSAY:\n{state.essay}\n\n"
        f"Find grammar mistakes, wordy sentences, and unclear phrasing. "
        f"List up to 5 of the most important problems. For each, quote the short "
        f"snippet and give a corrected or tighter version. "
        f"End with a score on a new line like: Score: 6/10"
    )
    return {
        "grammar_feedback": response.content,
        "messages": ["[check_grammar_and_clarity] Done"]
    }


def check_structure_and_flow(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are a writing coach focused on organization. Topic: '{state.topic}'.\n\n"
        f"ESSAY:\n{state.essay}\n\n"
        f"Review the introduction (hook and thesis), paragraph order, transitions "
        f"between ideas, and the conclusion. Point out what works and what does not. "
        f"Keep it under 8 sentences. "
        f"End with a score on a new line like: Score: 6/10"
    )
    return {
        "structure_feedback": response.content,
        "messages": ["[check_structure_and_flow] Done"]
    }


def check_argument_strength(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are a critical-thinking tutor. Topic: '{state.topic}'.\n\n"
        f"ESSAY:\n{state.essay}\n\n"
        f"Assess whether the essay's claims are supported with reasons and evidence. "
        f"Flag unsupported claims, logical gaps, and missing counter-arguments. "
        f"Keep it under 8 sentences. "
        f"End with a score on a new line like: Score: 6/10"
    )
    return {
        "argument_feedback": response.content,
        "messages": ["[check_argument_strength] Done"]
    }


def decide_revision_level(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are the lead essay reviewer. Topic: '{state.topic}'.\n\n"
        f"Essay overview:\n{state.essay_overview}\n\n"
        f"Here are three specialist reports:\n\n"
        f"GRAMMAR & CLARITY:\n{state.grammar_feedback}\n\n"
        f"STRUCTURE & FLOW:\n{state.structure_feedback}\n\n"
        f"ARGUMENT STRENGTH:\n{state.argument_feedback}\n\n"
        f"Decide: does this essay need a LIGHT POLISH (solid foundation, small fixes) "
        f"or a MAJOR REVISION (weak structure or argument, off-topic, or several low scores)?\n\n"
        f"Reply STRICTLY in this JSON format (no other text):\n"
        f'{{"needs_major_revision": true/false, "reason": "one sentence explanation"}}'
    )
    try:
        text = response.content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        result = json.loads(text)
        needs_major = bool(result["needs_major_revision"])
        reason = result["reason"]
    except (json.JSONDecodeError, KeyError):
        needs_major = False
        reason = "Could not parse decision, defaulting to light polish."

    return {
        "needs_major_revision": needs_major,
        "decision_reason": reason,
        "messages": [f"[decide_revision_level] major_revision={needs_major}"]
    }


def essay_polish_suggestions(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are a friendly writing coach. The essay topic is: '{state.topic}'.\n\n"
        f"The essay is in good shape and needs only a LIGHT POLISH. "
        f"Based on these specialist reports, write concise feedback for the student:\n\n"
        f"GRAMMAR & CLARITY: {state.grammar_feedback}\n"
        f"STRUCTURE & FLOW: {state.structure_feedback}\n"
        f"ARGUMENT STRENGTH: {state.argument_feedback}\n\n"
        f"Start with what works well, then give a short prioritized list of line-level "
        f"improvements with before -> after examples. End with one encouraging sentence."
    )
    return {
        "final_feedback": f"LIGHT POLISH SUGGESTIONS\n{'='*45}\n{response.content}",
        "messages": ["[essay_polish_suggestions] Generated polish suggestions"]
    }


def essay_revision_plan(state: EssayState) -> dict:
    response = llm.invoke(
        f"You are a supportive writing coach. The essay topic is: '{state.topic}'.\n\n"
        f"The essay needs a MAJOR REVISION. Based on these specialist reports, "
        f"create a step-by-step revision plan:\n\n"
        f"GRAMMAR & CLARITY: {state.grammar_feedback}\n"
        f"STRUCTURE & FLOW: {state.structure_feedback}\n"
        f"ARGUMENT STRENGTH: {state.argument_feedback}\n\n"
        f"Briefly explain why, then give numbered steps in priority order "
        f"(argument and structure first, grammar last), each with a concrete action. "
        f"End with a short checklist for re-reading the new draft, and a kind closing line."
    )
    return {
        "final_feedback": f"MAJOR REVISION PLAN\n{'='*45}\n{response.content}",
        "messages": ["[essay_revision_plan] Generated revision plan"]
    }


def route_after_decision(state: EssayState) -> str:
    if state.needs_major_revision:
        return "revision"
    else:
        return "polish"


graph = StateGraph(EssayState)

graph.add_node("understand_essay", understand_essay)
graph.add_node("check_grammar_and_clarity", check_grammar_and_clarity)
graph.add_node("check_structure_and_flow", check_structure_and_flow)
graph.add_node("check_argument_strength", check_argument_strength)
graph.add_node("decide_revision_level", decide_revision_level)
graph.add_node("essay_polish_suggestions", essay_polish_suggestions)
graph.add_node("essay_revision_plan", essay_revision_plan)

graph.add_edge(START, "understand_essay")

graph.add_edge("understand_essay", "check_grammar_and_clarity")
graph.add_edge("understand_essay", "check_structure_and_flow")
graph.add_edge("understand_essay", "check_argument_strength")

graph.add_edge("check_grammar_and_clarity", "decide_revision_level")
graph.add_edge("check_structure_and_flow", "decide_revision_level")
graph.add_edge("check_argument_strength", "decide_revision_level")

graph.add_conditional_edges(
    "decide_revision_level",
    route_after_decision,
    {
        "polish": "essay_polish_suggestions",
        "revision": "essay_revision_plan",
    }
)

graph.add_edge("essay_polish_suggestions", END)
graph.add_edge("essay_revision_plan", END)

app = graph.compile()


def run_essay_feedback(essay: str, topic: str):
    print("=" * 55)
    print("  ESSAY FEEDBACK GRAPH")
    print(f"  Topic: \"{topic}\"")
    print("=" * 55)

    result = app.invoke({
        "essay": essay,
        "topic": topic,
        "messages": [],
    })

    print("\n" + "=" * 55)
    print(f"  DECISION: {'MAJOR REVISION' if result['needs_major_revision'] else 'LIGHT POLISH'}")
    print(f"  Reason: {result['decision_reason']}")
    print("=" * 55)
    print(f"\n{result['final_feedback']}")

    print("\n" + "-" * 55)
    print("  MESSAGE LOG")
    print("-" * 55)
    for msg in result["messages"]:
        print(f"  {msg}")

    return result


def read_multiline(prompt: str) -> str:
    print(prompt)
    print("  (paste your text, then type END on a new line)")
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  ESSAY FEEDBACK GRAPH")
    print("=" * 55)
    print("\n  Paste your essay topic and essay, and I'll review it")
    print("  with three specialists working in parallel.")
    print("  Type 'quit' at the topic prompt to exit.\n")

    while True:
        topic = input("  Essay topic > ").strip()

        if topic.lower() in ("quit", "exit", "q"):
            print("\n  Keep writing. Goodbye!\n")
            break

        if not topic:
            continue

        essay = read_multiline("\n  Essay:")
        if not essay:
            continue

        run_essay_feedback(essay, topic)
        print("\n")

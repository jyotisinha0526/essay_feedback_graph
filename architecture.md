# Essay Feedback Graph -- Architecture

## How It Works

```
Student provides essay topic + essay text
        |
        v
  [understand_essay] -- essay type, summary, on-topic check, length
        |
        +---> [check_grammar_and_clarity]   \
        |                                    |
        +---> [check_structure_and_flow]     +--> run in PARALLEL
        |                                    |
        +---> [check_argument_strength]     /
        |
        v
  [decide_revision_level] -- reads all 3 reports, light polish vs major revision
        |
        +-- LIGHT POLISH ----> [essay_polish_suggestions] --> small line-level fixes
        |
        +-- MAJOR REVISION --> [essay_revision_plan]      --> step-by-step rewrite plan
        |
        v
  Final feedback printed to student
```

## Interactive Mode

```
$ python essay_feedback_graph.py

  =======================================================
    ESSAY FEEDBACK GRAPH
  =======================================================

    Paste your essay topic and essay, and I'll review it
    with three specialists working in parallel.
    Type 'quit' at the topic prompt to exit.

    Essay topic > Should schools ban smartphones?

    Essay:
    (paste your text, then type END on a new line)
    ...essay text...
    END
    ...graph runs...
    DECISION: MAJOR REVISION
    ...

    Essay topic > quit
    Keep writing. Goodbye!
```

## Graph Structure (Detailed)

```
                    +-------+
                    | START |
                    +---+---+
                        |
                        v
            +-----------+-----------+
            |    understand_essay   |
            |                       |
            | Essay type, summary   |
            | On topic? Length:     |
            |  SHORT/MEDIUM/LONG    |
            +-----------+-----------+
                        |
           PARALLEL FAN-OUT (3 edges from one node)
          /             |              \
         v              v               v
+--------+-----+ +-------+------+ +------+--------+
|  check_      | |  check_      | |  check_       |
|  grammar_    | |  structure_  | |  argument_    |
|  and_clarity | |  and_flow    | |  strength     |
|              | |              | |               |
| mistakes,    | | intro, order,| | claims vs     |
| wordiness,   | | transitions, | | evidence,     |
| unclear text | | conclusion   | | logical gaps  |
+--------+-----+ +-------+------+ +------+--------+
         \              |               /
          FAN-IN (all 3 must finish)
                        |
                        v
          +-------------+-------------+
          |   decide_revision_level   |
          |                           |
          | Reads all 3 reports       |
          | Returns JSON:             |
          | {needs_major_revision,    |
          |  reason}                  |
          +-------------+-------------+
                        |
               CONDITIONAL EDGE
              route_after_decision()
                   /         \
      false       /           \      true
  (LIGHT POLISH) /             \  (MAJOR REVISION)
                v               v
    +-----------+--------+  +---+--------------+
    | essay_polish_      |  | essay_revision_  |
    | suggestions        |  | plan             |
    |                    |  |                  |
    | What works well    |  | Why it needs a   |
    | Before -> after    |  | rewrite          |
    | line-level fixes   |  | Numbered steps   |
    | Encouraging close  |  | by priority      |
    |                    |  | Re-read checklist|
    +-----------+--------+  +---+--------------+
                \               /
                 \             /
                  v           v
                  +----+----+
                  |   END   |
                  +---------+
```

## State Fields

```
EssayState
|
|-- essay                     <-- set by user input
|-- topic                     <-- set by user input
|-- essay_overview            <-- written by understand_essay
|-- grammar_feedback          <-- written by check_grammar_and_clarity
|-- structure_feedback        <-- written by check_structure_and_flow
|-- argument_feedback         <-- written by check_argument_strength
|-- needs_major_revision      <-- written by decide_revision_level
|-- decision_reason           <-- written by decide_revision_level
|-- final_feedback            <-- written by essay_polish_suggestions OR essay_revision_plan
|-- messages                  <-- appended by ALL nodes (operator.add)
```

## LangGraph Concepts Used

| Concept | Where in Code | What It Does |
|---------|--------------|--------------|
| State (Pydantic) | `EssayState` class | Typed data that flows through every node |
| Nodes | `understand_essay`, `check_*`, etc. | Functions that read state, do one job, return updates |
| Parallel Execution | 3 edges from `understand_essay` | LangGraph runs all 3 check nodes simultaneously |
| Fan-In | 3 edges into `decide_revision_level` | Waits for all parallel nodes to finish |
| Conditional Edge | `route_after_decision()` | Routes to polish or revision based on `needs_major_revision` |
| Graph Compilation | `graph.compile()` | Turns graph definition into runnable `app` |
| Invocation | `app.invoke({...})` | Runs the graph with initial state |
| Message Accumulation | `Annotated[list, operator.add]` | Parallel nodes append without overwriting |

## Tech Stack

| Component | Purpose |
|-----------|---------|
| LangGraph | Graph orchestration -- nodes, edges, parallel, conditional |
| LangChain | OpenAI LLM wrapper (ChatOpenAI) |
| OpenAI | gpt-4.1-mini -- cheap, fast, good enough for demo |
| Pydantic | State validation and type safety |
| python-dotenv | Load OPENAI_API_KEY from .env |

## File Structure

```
langgraph_framework/
|-- essay_feedback_graph.py     Main code (graph + interactive loop)
|-- architecture.md             This file
|-- architecture.drawio         Visual diagram (open with draw.io extension)
|-- requirements.txt            4 dependencies
|-- .env                        OPENAI_API_KEY (not committed)
|-- .env.example                Template for .env
|-- .gitignore                  Ignores .env, venv, __pycache__
```

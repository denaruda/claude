# Agent Builder Skill

## Purpose
Grade existing agents against a quality rubric, identify gaps in the roster,
and build new agents or skills to fill them.

Use this when:
- An agent isn't performing well (grade it, find the issue, fix it)
- The pipeline needs a capability that doesn't exist (build a new agent)
- A skill's system prompt needs updating based on new learnings

## Inputs
- `agent_file` — path to an existing agent `.py` file (for grading)
- `requirements` — description of what the new agent should do (for building)
- Optional: `performance_data` — examples of bad outputs to grade against

## Steps

### For Grading an Existing Agent
1. Read the agent file and its associated skill file (if any)
2. Score against the rubric (see below)
3. Identify specific weaknesses
4. Output a graded report with actionable fixes
5. Optionally apply the fixes directly

### For Building a New Agent
1. Analyze the requirements
2. Check the roster — does something similar already exist?
3. Define: inputs, purpose, steps, negatives, outputs, success criteria, destination
4. Write the Python agent file following the existing patterns
5. Write the Claude Code skill markdown file
6. Update `data/roster.json` with the new agent

## Grading Rubric (10-point scale per dimension)

| Dimension | What to Check |
|-----------|---------------|
| **Clarity of Purpose** | Does the agent have exactly ONE job? |
| **Input Handling** | Does it handle missing/malformed inputs gracefully? |
| **System Prompt Quality** | Is the LLM prompt tight, specific, and structured? |
| **Output Structure** | Does output follow a consistent, parseable schema? |
| **Error Handling** | Does it fail loudly and clearly vs silently? |
| **Handoff Readiness** | Can the next agent in the pipeline consume its output without transformation? |
| **Observability** | Does it log progress clearly using rich console? |
| **Idempotency** | Can it be run twice on the same input without issues? |

## What This Skill Does NOT Do
- Does not run agents (only builds/grades them)
- Does not modify the Orchestrator's logic
- Does not delete agents (only adds or improves)

## Outputs
- `graded_report.json` — scores per dimension + specific issues + recommendations
- `<new_agent_name>.py` — new agent file (if building)
- `<new_agent_name>.md` — new skill file (if building)
- Updated `data/roster.json` (if adding new agent)

## Success Looks Like
- Grade report has specific, actionable fixes (not vague suggestions)
- New agents follow the exact same structure as existing ones
- New agent is immediately usable in the pipeline with no manual edits

## Destination
- New agents → `agents/` or `skills/`
- New skill files → `.claude/skills/`
- Grade reports → `outputs/agent_builder/`

## Usage
```bash
# Grade an existing agent
python agents/agent_builder.py --grade agents/image_downloader.py

# Build a new agent
python agents/agent_builder.py --build "An agent that resizes images to standard ad dimensions (1:1, 9:16, 16:9) and adds padding"

# Fix a failing agent
python agents/agent_builder.py --grade agents/clustering.py --fix
```

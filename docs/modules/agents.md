# Agents: the team that writes a video

**Why:** separate roles catch what one writer misses, and limits keep each video's use of the Claude plan small.
**UI:** the Stages list on a video, Channel > What it takes. **Code:** `agents/` (models, ceilings, prompts), `backend/app/modules/agents`, `videos/{stages,script_stages}.py`.

## Roles
Scout, Researcher, Scriptwriter, Fact-checker, Editor, Scene writer, Metadata writer. Each is one call with its own prompt, model and ceiling (`agents/agents.json`).

## Rules
- Roles pass validated JSON (`agents/handoffs.py`), never a conversation. A bad answer is sent back once, then the stage fails (`content/claude.ask`).
- The fact-checker sees only stored excerpts and returns verdicts. It has no field that could hold a rewrite.
- At most two revisions, and a revision can change only the segments named in a fix (`script_stages.approved_draft`). After that the owner decides. The editor can be overruled, facts cannot.
- A short skips research when 3 or more checked sources of released videos cover its topic (`facts/store.approved_sources`).
- Before every call the video must have the role's ceiling left in its token budget (`costs/budget.require_tokens`).
- Every stage is stored before the next starts. A retry begins at the stage that failed (`stages.run_stage`).
- Timing, cliffhanger, numbers in post text, licenses, budget and the AI label are code, not model work.

## Traps
- `max_tokens` limits what a call may write, not what it reads. The token budget counts both, without cached context.
- `"model": "owner"` is the model from Settings.
- A prompt change works at once. Make a new version file instead of editing the old one.
- Repeats: nearly the same words are refused by code; close in meaning only sends the topic to the Scout, with the 3 nearest videos (`content/similarity.Covered`). The meaning model (220 MB, runs locally) is downloaded to `/data/cache/models` on first use. Without it, only words are compared. It is weak at matching Filipino with English titles.

Tests: `backend/tests/test_agents.py`.

# Token Efficiency Review — Coding Coach

> Revisit this before implementing any phase that touches the Anthropic SDK.
> Target user: students with tight budgets. Every unnecessary token is a real cost.

---

## The 8 Problems (and fixes)

### 1. Pre-baked hints exist but are ignored

**Problem**: `problems.json` already has 3 graduated hints per problem. The original design
plans an LLM hint engine that fires on every `:hint` command, making the pre-baked hints
useless and charging for something already written for free.

**Fix**: Use pre-baked hints for requests 1–3. Only call the LLM if the student explicitly
asks for a 4th hint (all pre-baked exhausted) AND cap LLM hints at 2 per problem.

**Status**: Baked into Phase 3 + Phase 4 roadmap. ✅

---

### 2. Auto-hint on idle fires without consent

**Problem**: Original design: "idle > threshold → auto-hint (level 1)." An API call
triggered by the student going to the bathroom. Students can't see this happening.

**Fix**: Delete this feature. All hints must be triggered by an explicit `:hint` command.

**Status**: Removed from Phase 3 orchestrator design. ✅

---

### 3. Complexity analyzer runs on every `:submit`

**Problem**: A student making 10 attempts burns 10 Big-O analysis calls, even when
consecutive attempts differ only by a variable rename.

**Fix**: Run complexity analysis exactly once — on the first `:submit` that passes all
tests. Cache the result in the session object. Never re-analyze.

**Status**: Baked into Phase 3 (orchestrator complexity cache) and Phase 6 (analyzer). ✅

---

### 4. No prompt caching anywhere in the design

**Problem**: The hint engine system prompt and the problem description/starter code are
identical across every hint call for the same problem. Without caching, full input token
price is paid every time. At Haiku rates, caching cuts input cost by ~90%.

**Fix**: Structure every API call as a two-part prompt:
- **Cacheable prefix**: system prompt + problem description + starter code
  → mark with `cache_control: {"type": "ephemeral"}`
- **Dynamic suffix**: current code snapshot (changes per call)

Both the hint engine (Phase 4) and complexity analyzer (Phase 6) must follow this pattern.

**Status**: Baked into Phase 3 constraints and Phase 4/6 tasks. ✅

---

### 5. Code history grows unbounded in context

**Problem**: Original design: "User's code history (list of snapshots)." If passed to LLM
on every hint call, by hint #3 the full edit history goes into context. A 30-minute session
can generate hundreds of snapshots.

**Fix**: The orchestrator holds only the current code snapshot + the diff from starter code.
Never accumulate snapshots. The LLM gets `(problem, current_code, diff_from_starter)` — not
a replay of every keystroke.

**Status**: Baked into Phase 3 orchestrator design. ✅

---

### 6. Wrong model tier for each task

**Problem**: No model selection strategy in the original design. Default behavior is to use
whatever is convenient, likely Sonnet or Opus for tasks that don't need it.

**Fix — model assignment by task complexity**:
| Task | Model | Reason |
|---|---|---|
| Hint generation (Socratic, conversational) | Haiku | Fast, cheap, good enough for coached prompts |
| Complexity analysis (structured JSON) | Haiku | Narrow task, structured output, no deep reasoning needed |
| Personalized study plan (one per session end) | Sonnet | Higher reasoning quality justified for summary |

**Status**: Must be enforced during Phase 4 (hints) and Phase 6 (complexity). ⬜ Not yet implemented.

---

### 7. Analytics sub-agent uses LLM for SQL-level work

**Problem**: Phase 7 plan calls LLM to "identify weakness patterns." Tracking
`{topic: solve_rate}` is a GROUP BY query. Paying tokens for `SELECT AVG(solved) GROUP BY topic`
is waste.

**Fix**: SQLite analytics with pure Python logic for all stat aggregation.
Only use one LLM call — at session end, to generate a *personalized study plan* recommendation
using the aggregated stats as input. Not per-event, not per-attempt.

**Status**: Must be enforced during Phase 7 implementation. ⬜ Not yet implemented.

---

### 8. No streaming with early termination

**Problem**: Hints are displayed as they arrive, but the original design uses blocking API
calls. Students can't cancel a hint mid-stream if the first sentence already answered their
question. Every token in the response is billed even if the student stops reading.

**Fix**: Use `client.messages.stream()` for hint generation. Display tokens as they arrive.
This isn't primarily about cancellation (that's complex), but about UX — streaming feels
faster and students can stop reading when they have enough. Future optimization: add a
`# :stop` magic comment to cancel mid-stream.

**Status**: Nice-to-have; implement during Phase 4 if time allows. ⬜ Not yet implemented.

---

## Checklist — Before Each Phase

Before implementing any phase that calls the Anthropic SDK, verify:

- [ ] Pre-baked data used first; LLM is last resort
- [ ] Prompt caching applied (cacheable prefix separated from dynamic suffix)
- [ ] Correct model tier selected (Haiku for narrow tasks, Sonnet for synthesis)
- [ ] No unbounded context growth (snapshots not accumulated)
- [ ] LLM calls are explicit-only (no background/idle triggers)
- [ ] Analytics tasks that can be done in SQL are not sent to the LLM

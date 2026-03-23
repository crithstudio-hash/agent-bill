# agent-bill: Hyper Audit Report

**Date**: March 23, 2026
**Auditors**: Code Reviewer (Opus), Product Manager (Sonnet), Security Auditor (Sonnet)
**Scope**: Full codebase, adoption UX, security, reliability

---

## Overall Verdict

The technical foundation is solid: zero deps, clean dataclasses, thread-safe accumulation, good alias coverage, `to_json()` on receipts. The gap is in the **surface layer**: integration friction, demo experience, and three small missing features that would flip adoption.

**No critical security vulnerabilities found.** No eval, exec, pickle, file I/O, or network calls.

---

## Part 1: Bugs to Fix (By Priority)

### CRITICAL

| # | File:Line | Issue | Fix |
|---|-----------|-------|-----|
| 1 | tracker.py:84-90 | Budget warning fires OUTSIDE the lock — TOCTOU race, can double-fire under threads | Capture a `just_exceeded` flag inside the lock, fire warning outside |
| 2 | prices.py:133-136 | Prefix match on `"gpt-4turbo"` (no hyphen) silently matches `"gpt-4"` at wrong price | Require next char after prefix is `-` or end-of-string |
| 3 | tracker.py:37-46 | Negative token counts silently produce wrong costs, can drive total negative | `ValueError` if `input_tokens < 0` or `output_tokens < 0` |

### HIGH

| # | File:Line | Issue | Fix |
|---|-----------|-------|-----|
| 4 | tracker.py:121-174 | `receipt()` iterates `_calls` without lock — race with `record()`/`reset()` | Snapshot `_calls` under the lock at top of `receipt()` |
| 5 | prices.py:154-172 | `register_price()` mutates global `PRICES` affecting all Bill instances in process | Document prominently, or add per-instance price override map |
| 6 | tracker.py:80 | Float accumulation drift — `_running_cost += cost` drifts over thousands of calls | Use `math.fsum()` for final total in `receipt()` |
| 7 | tracker.py:55-56 | `cost_override` accepts negative values | Validate `cost_override >= 0` |
| 8 | tracker.py:27 | `Bill(budget_usd=-1.0)` accepted — every call triggers warning | Validate `budget_usd > 0` if not None |

### MEDIUM

| # | File:Line | Issue | Fix |
|---|-----------|-------|-----|
| 9 | tracker.py:35 | `__import__("threading")` is obscure — breaks IDE nav + static analysis | Normal `import threading` at top |
| 10 | prices.py:134 | `sorted(PRICES, key=len, reverse=True)` runs on every unknown lookup — O(n log n) | Precompute `_SORTED_KEYS`, invalidate on `register_price()` |
| 11 | tracker.py:139-141 | `lookup()` called per-call inside `receipt()` loop — redundant | Cache provider per model or lookup once per model key |
| 12 | formatting.py:21 | Model names >22 chars silently truncated with no ellipsis | Add `...` suffix for truncated names |
| 13 | formatting.py:24 | `{input_tokens:>7,}` overflows at 10M+ tokens (7-char width) | Widen to `>9` for 128K context windows |
| 14 | models.py:62 | `default=str` in `to_json()` silently converts non-serializable types | Document or remove the catch-all |

### LOW

| # | File:Line | Issue | Fix |
|---|-----------|-------|-----|
| 15 | tracker.py:174-178 | `reset()` keeps budget but this is undocumented | Add docstring note |
| 16 | tracker.py:16 | No `__repr__` on Bill — debugger shows `<Bill object at 0x...>` | Add `__repr__` returning call count + total cost |
| 17 | models.py:19 | `metadata` dict can hold non-serializable objects, breaks `to_json()` | Document "must be JSON-serializable" |

---

## Part 2: Missing Features That Would Flip Adoption

These are the **three highest-impact features** identified across all auditors. Each is under 50 lines and doesn't add weight.

### Feature 1: Context Manager with Auto-Print (~30 lines)

**Problem**: Developers integrate correctly but forget to call `receipt_text()`, or their agent crashes before reaching the print.

```python
with Bill.session(budget_usd=5.0) as bill:
    bill.record("gpt-4o", input_tokens=1200, output_tokens=400)
# Receipt prints automatically on exit, even on exception
```

**Why it matters**: Guarantees the receipt always appears. Makes integration feel like one logical unit. The single biggest drop-off is "I added the tracking but never saw the output."

### Feature 2: SDK Response Auto-Parser (~40 lines)

**Problem**: The #1 friction point is manually extracting `input_tokens` and `output_tokens` from different SDK response objects.

```python
# Instead of this (3 args, must know SDK field names):
bill.record("gpt-4o", input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens)

# Just this (2 args, auto-extracts):
bill.record_response("gpt-4o", response)
```

**How it works**: Duck-type check the response object for known patterns:
- OpenAI: `response.usage.prompt_tokens` / `completion_tokens`
- Anthropic: `response.usage.input_tokens` / `output_tokens`
- Generic: any `.usage` with token count attributes

**Why it matters**: Reduces per-call integration from 3 arguments to 2. Removes the need to know which SDK uses which field names. This is the difference between "I tried it" and "I kept it."

### Feature 3: `bill.checkpoint(label)` — Mid-Run Cost Snapshot (~15 lines)

**Problem**: Long-running agents have no heartbeat. Developers want "I'm at $0.08 at step 7 of 20" without the full receipt wall.

```python
bill.checkpoint("after research phase")
# prints: [checkpoint] after research phase -- $0.0238 so far (3 calls)
```

**Why it matters**: This is the most tweetable output — a live terminal showing cost accumulating in real time. Also solves the debugging use case: "at which point did my agent go from cheap to expensive?"

---

## Part 3: Adoption Improvements (No Code Changes)

### README Fixes

| Issue | Fix |
|-------|-----|
| Quickstart says `pip install -e .` — signals "not production-ready" | Change to `pip install agent-bill` when on PyPI, add note it's pre-release until then |
| No badge row (PyPI, Python, license, CI) | Add badges — instant credibility signal |
| Never answers "why not just print tokens?" | Add a "Why agent-bill?" section: multi-model attribution, dollar conversion, budget alerting |
| `record()` return value not shown | Add example: `call = bill.record(...); print(call.cost_usd)` |

### Demo Improvements

| Issue | Fix |
|-------|-----|
| Demo says "simulating" upfront — removes tension | Lead with the receipt, explain it's simulated after |
| Numbers aren't surprising — no "aha" moment | Add insight: "Claude Sonnet is 73% of your bill but only 40% of your calls" |
| No next step after demo exits | Print: "Add to your agent in 3 lines:" with code snippet |
| Receipt total is buried at bottom | Move TOTAL COST to the top, breakdown below |

### Viral Potential

| Issue | Fix |
|-------|-----|
| Terminal receipt looks fine in mono but not in screenshot | Tighten formatting, make numbers bold with ANSI colors (optional flag) |
| Cost insight not highlighted | Add a "Insight:" line: "Your cheapest model handled 40% of calls for 0.2% of cost" |

---

## Part 4: Security Summary

| Check | Result |
|-------|--------|
| Unsafe deserialization (pickle, eval, exec) | CLEAR |
| Path traversal | CLEAR — no file I/O |
| Injection (SQL, shell, subprocess) | CLEAR |
| Data leakage (API keys, PII) | CLEAR — note: metadata dict appears in to_json() |
| Denial of service | CLEAR — all loops bounded |
| Thread safety | 3 MEDIUM issues (budget warning race, receipt() without lock, global PRICES mutation) |
| Float precision | 1 MEDIUM issue (accumulation drift at scale) |
| Supply chain | CLEAR — zero runtime deps |
| Cross-platform | CLEAR — no platform-specific code |
| Test suite trust | STRONG — one weak test (negative tokens) |

---

## Part 5: Missing Test Coverage

| Missing Test | Priority |
|-------------|----------|
| Concurrent `record()` from multiple threads | HIGH |
| `resolve_model()` prefix matching with no-hyphen variants | HIGH |
| `receipt()` on a Bill with 0 calls | MEDIUM |
| `format_receipt()` with model names >22 chars | MEDIUM |
| `to_json()` with non-serializable metadata | MEDIUM |
| `Bill(budget_usd=-1.0)` behavior | MEDIUM |
| `cost_override` with negative value | MEDIUM |
| CLI `demo` and `prices` commands via `capsys` | Already covered |

---

## Part 6: Prioritized Action Plan

### Do First (before any public use)

1. Fix budget warning race (move flag inside lock) — 5 lines changed
2. Fix prefix matching (require `-` or end-of-string after match) — 1 line changed
3. Add negative token validation — 3 lines added
4. Fix `receipt()` thread safety (snapshot under lock) — 3 lines added
5. Replace `__import__("threading")` with normal import — 2 lines changed

### Do Next (before v0.2.0)

6. Add `Bill.session()` context manager — 30 lines
7. Add `bill.record_response()` auto-parser — 40 lines
8. Add `bill.checkpoint()` — 15 lines
9. Precompute sorted prefix keys — 5 lines
10. Add `__repr__` on Bill — 3 lines
11. Validate `budget_usd > 0` and `cost_override >= 0` — 4 lines

### Do Before Launch

12. Fix README (badges, quickstart, "why agent-bill?" section)
13. Publish to PyPI
14. Add missing tests (concurrent, prefix edge cases, zero calls)

---

## Conclusion

**The core is sound.** Zero deps, clean architecture, correct math, no security issues. The bugs are real but fixable in under an hour. The three missing features (context manager, response parser, checkpoint) are each under 50 lines and would transform this from "interesting demo" to "thing I keep in my projects."

The single most impactful change: **`bill.record_response("gpt-4o", response)`** — this eliminates the #1 friction point (manually extracting token counts from SDK responses) and is the difference between a developer trying it once vs. keeping it.

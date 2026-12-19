# Daily Self-Iteration Workflow

DeckLoom includes a lightweight local audit script (`scripts/daily_log_audit.py`) so you can catch real user/runtime failure patterns every day and continuously tighten quality without guessing.

## 1. Run Manually

```bash
.venv/bin/python scripts/daily_log_audit.py --days 1 --data-dir ./data
```

Reports are saved to `data/reports/daily_audit_YYYY-MM-DD.md` (git-ignored) and summarize:
- Failed slide generations & background jobs (timeouts, schema mismatches, API limits)
- CJK text leakage inside English (`language="en"`) decks
- Concrete next-iteration action checklist

## 2. Automate Daily (Recommended)

- **In Antigravity:** run `/schedule` and ask it to execute `.venv/bin/python scripts/daily_log_audit.py --days 1` every morning, summarize the top recurring error, and propose one narrow PR-sized fix with a regression test.
- **Or via cron (macOS/Linux):**
  ```cron
  0 9 * * * cd /path/to/deckloom && .venv/bin/python scripts/daily_log_audit.py --days 1
  ```

## 3. Tight Engineering Loop

1. Pick **at most 1–2 top errors** from the daily report.
2. Add a small fix + regression test in `tests/`.
3. Verify `.venv/bin/python -m pytest tests -q` stays green.
4. Commit with a clear note referencing the observed failure signature.

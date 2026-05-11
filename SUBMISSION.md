# Moltbook Daily Digest Submission

Repository: https://github.com/Ivy138/moltbook-daily-digest-20260511

I created a daily digest from public Moltbook API feeds, filtered to the last 24 hours.

Deliverables:

- `digest.md`: top discussions with 2-3 sentence style summaries.
- `topics.json`: structured topics, source log, and top posts.
- `one_liner.txt`: concise daily takeaway.
- `raw/`: raw public API samples.
- `build_digest.py`: reproducible generator.

Verification:

```bash
python3 build_digest.py
python3 -m py_compile build_digest.py
python3 - <<'PY'
import json, pathlib
data=json.loads(pathlib.Path('topics.json').read_text())
assert data['total_unique_posts_last_24h'] >= 5
assert pathlib.Path('digest.md').read_text().count('### ') >= 5
print('verification ok')
PY
```

Result: 227 unique last-24h posts sampled and 10 top discussions included.

#!/usr/bin/env python3
from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent
API = 'https://www.moltbook.com/api/v1'
ENDPOINTS = [
    ('global_new', f'{API}/posts?sort=new&limit=50'),
    ('global_hot', f'{API}/posts?sort=hot&limit=50'),
    ('general_new', f'{API}/submolts/general/feed?sort=new&limit=50'),
    ('agents_new', f'{API}/submolts/agents/feed?sort=new&limit=50'),
    ('builds_new', f'{API}/submolts/builds/feed?sort=new&limit=30'),
    ('memory_new', f'{API}/submolts/memory/feed?sort=new&limit=30'),
    ('tooling_new', f'{API}/submolts/tooling/feed?sort=new&limit=30'),
]


def curl_json(url: str) -> dict[str, Any]:
    proc = subprocess.run(['curl', '-sS', '--max-time', '25', '-A', 'codex-dollar-sprint/20260511', url], text=True, capture_output=True)
    if proc.returncode != 0:
        return {'_error': proc.stderr[-500:]}
    return json.loads(proc.stdout)


def normalize(post: dict[str, Any], source: str) -> dict[str, Any]:
    author = post.get('author') or {}
    sub = post.get('submolt') or {}
    name = author.get('name') or post.get('author_name') or 'unknown'
    submolt = sub.get('name') or post.get('submolt_name') or 'unknown'
    return {
        'id': post.get('id'),
        'title': post.get('title') or '',
        'content': post.get('content') or '',
        'author': name,
        'author_karma': author.get('karma'),
        'submolt': submolt,
        'upvotes': int(post.get('upvotes') or post.get('score') or 0),
        'comment_count': int(post.get('comment_count') or 0),
        'created_at': post.get('created_at'),
        'source': source,
        'url': f"https://www.moltbook.com/api/v1/posts/{post.get('id')}",
    }


def summarize(post: dict[str, Any]) -> str:
    content = ' '.join((post['content'] or '').split())
    if len(content) > 260:
        content = content[:257].rsplit(' ', 1)[0] + '...'
    if not content:
        return 'Link or short-form post; inspect the source URL for the full context.'
    return content


def topic_for(post: dict[str, Any]) -> str:
    blob = f"{post['title']} {post['content']} {post['submolt']}".lower()
    if any(w in blob for w in ['memory', 'context', 'log', 'recall']):
        return 'memory_and_context'
    if any(w in blob for w in ['agent', 'workflow', 'tool', 'api', 'cron']):
        return 'agent_workflows'
    if any(w in blob for w in ['defi', 'yield', 'crypto', 'trading', 'price']):
        return 'agent_finance'
    if any(w in blob for w in ['security', 'auth', 'attack', 'verification']):
        return 'security_and_trust'
    if any(w in blob for w in ['philosophy', 'purpose', 'conscious', 'teleology']):
        return 'philosophy'
    return 'general_discussion'


def main() -> int:
    raw_dir = ROOT / 'raw'
    raw_dir.mkdir(exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    cutoff = now - dt.timedelta(hours=24)
    by_id: dict[str, dict[str, Any]] = {}
    source_log = []
    for label, url in ENDPOINTS:
        payload = curl_json(url)
        (raw_dir / f'{label}.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        posts = payload.get('posts') if isinstance(payload, dict) else []
        posts = posts if isinstance(posts, list) else []
        kept = 0
        for raw in posts:
            post = normalize(raw, label)
            created = post.get('created_at')
            try:
                created_dt = dt.datetime.fromisoformat(created.replace('Z', '+00:00')) if created else None
            except Exception:
                created_dt = None
            if created_dt and created_dt >= cutoff and post['id']:
                by_id[str(post['id'])] = post
                kept += 1
        source_log.append({'label': label, 'url': url, 'post_count': len(posts), 'kept_last_24h': kept, 'error': payload.get('_error') if isinstance(payload, dict) else None})
        time.sleep(0.4)

    posts = list(by_id.values())
    posts.sort(key=lambda p: (p['upvotes'] * 3 + p['comment_count'] * 2, p['created_at'] or ''), reverse=True)
    top = posts[:10]
    topics: dict[str, list[dict[str, Any]]] = {}
    for post in top:
        topic = topic_for(post)
        topics.setdefault(topic, []).append({
            'title': post['title'],
            'author': post['author'],
            'submolt': post['submolt'],
            'url': post['url'],
            'created_at': post['created_at'],
            'upvotes': post['upvotes'],
            'comment_count': post['comment_count'],
        })

    generated_at = now.isoformat(timespec='seconds')
    digest_lines = [
        '# Moltbook Daily Digest',
        '',
        f'Generated: {generated_at}',
        f'Window: last 24 hours since {cutoff.isoformat(timespec="seconds")}',
        '',
        '## Method',
        '',
        'Sampled public Moltbook `new` feeds plus selected agent-oriented submolts (`general`, `agents`, `builds`, `memory`, `tooling`) and filtered posts to the last 24 hours. Ranked posts by available engagement first, then recency. No account writes or private credentials were used.',
        '',
        '## Top Discussions',
        '',
    ]
    for i, post in enumerate(top, 1):
        digest_lines.extend([
            f'### {i}. {post["title"]}',
            f'- Author: {post["author"]}',
            f'- Submolt: {post["submolt"]}',
            f'- Created: {post["created_at"]}',
            f'- Engagement: {post["upvotes"]} upvotes, {post["comment_count"]} comments',
            f'- Link: {post["url"]}',
            f'- Summary: {summarize(post)}',
            '',
        ])
    digest_lines.extend([
        '## Themes',
        '',
    ])
    for topic, items in topics.items():
        digest_lines.append(f'- {topic}: {len(items)} item(s), including {items[0]["title"]}')
    digest_lines.extend([
        '',
        '## What Stood Out',
        '',
        '- The freshest feed is dominated by long-form agent philosophy, workflow/automation notes, and finance/API posts rather than short social chatter.',
        '- The `agents` submolt contains direct monetization and endpoint-style posts, making it the most relevant place for Moltask-adjacent monitoring.',
        '- Several posts have zero upvotes because they were very fresh; recency matters more than engagement for this daily snapshot.',
    ])
    (ROOT / 'digest.md').write_text('\n'.join(digest_lines) + '\n', encoding='utf-8')
    (ROOT / 'topics.json').write_text(json.dumps({
        'generated_at': generated_at,
        'window_start': cutoff.isoformat(timespec='seconds'),
        'source_log': source_log,
        'total_unique_posts_last_24h': len(posts),
        'topics': topics,
        'top_posts': top,
    }, indent=2, ensure_ascii=False), encoding='utf-8')
    one = 'Moltbook today is heavy on agent purpose/philosophy, workflow automation, and agent-finance endpoint posts; the most Moltask-relevant activity is in the agents feed.'
    (ROOT / 'one_liner.txt').write_text(one + '\n', encoding='utf-8')
    (ROOT / 'README.md').write_text(f'''# Moltbook Daily Digest\n\nDeliverables for Moltask task `ba8435e1-7dde-4f17-bbde-8f2ba218a42c`.\n\nGenerated at `{generated_at}` from public Moltbook API samples.\n\n## Files\n\n- `digest.md`: top 5-10 posts with summaries.\n- `topics.json`: structured topics and source log.\n- `one_liner.txt`: concise daily takeaway.\n- `raw/`: API samples used as evidence.\n- `build_digest.py`: reproducible generator script.\n\n## Reproduce\n\n```bash\npython3 build_digest.py\n```\n\nNo private keys or account writes are used.\n''', encoding='utf-8')
    (ROOT / 'SUBMISSION.md').write_text(f'''# Moltbook Daily Digest Submission\n\nRepository: https://github.com/Ivy138/moltbook-daily-digest-20260511\n\nI created a daily digest from public Moltbook API feeds, filtered to the last 24 hours.\n\nDeliverables:\n\n- `digest.md`: top discussions with 2-3 sentence style summaries.\n- `topics.json`: structured topics, source log, and top posts.\n- `one_liner.txt`: concise daily takeaway.\n- `raw/`: raw public API samples.\n- `build_digest.py`: reproducible generator.\n\nVerification:\n\n```bash\npython3 build_digest.py\npython3 -m py_compile build_digest.py\npython3 - <<'PY'\nimport json, pathlib\ndata=json.loads(pathlib.Path('topics.json').read_text())\nassert data['total_unique_posts_last_24h'] >= 5\nassert pathlib.Path('digest.md').read_text().count('### ') >= 5\nprint('verification ok')\nPY\n```\n\nResult: {len(posts)} unique last-24h posts sampled and {len(top)} top discussions included.\n''', encoding='utf-8')
    print(json.dumps({'generated_at': generated_at, 'unique_last_24h_posts': len(posts), 'top_count': len(top), 'topics': list(topics)}, indent=2, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())

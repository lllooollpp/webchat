import json
import re
from pathlib import Path

base = Path('generated/2026-04-17-github-ai-fastest-growing')
md = base / 'article.md'
rk = base / 'ranking.json'

print('article_exists=' + str(md.exists()))
if md.exists():
    lines = md.read_text(encoding='utf-8').splitlines()
    recs = []
    for i, line in enumerate(lines):
        if '推荐语' in line:
            s = line.strip()
            j = i + 1
            while j < len(lines) and lines[j].strip() == '':
                j += 1
            if re.sub(r'[\s:：-]*$', '', s).endswith('推荐语') and j < len(lines):
                s = s + ' ' + lines[j].strip()
            txt = s.split('推荐语', 1)[-1].lstrip('：: -').strip()
            recs.append(txt)
            if len(recs) >= 3:
                break

    for idx, txt in enumerate(recs, 1):
        preview = (txt[:120] + '...') if len(txt) > 120 else txt
        print(f'MD_REC{idx}\tLEN={len(txt)}\tPREVIEW={preview}')

print('ranking_exists=' + str(rk.exists()))
if rk.exists():
    data = json.loads(rk.read_text(encoding='utf-8'))
    for i, repo in enumerate(data.get('repos', [])[:3], 1):
        rec = repo.get('recommendation', '') or ''
        print(f"JSON_REPO{i}\t{repo.get('full_name','')}\tREC_LEN={len(rec)}")

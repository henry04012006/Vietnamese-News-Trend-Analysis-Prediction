"""Export independent human-review pages with article evidence and count/baseline charts."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd


def export_review_pages(sample: pd.DataFrame, bursts: pd.DataFrame, out_dir: Path, catalog_version: str = '') -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    trajectories = {str(k): g.sort_values('date') for k, g in bursts.groupby('event_id')}
    people = sorted(set(sample.primary_annotator.dropna()) | set(sample.secondary_annotator.dropna()))
    people = [str(p) for p in people if str(p).strip()]
    manifest = {}
    for person in people:
        assigned = sample[(sample.primary_annotator == person) | (sample.secondary_annotator == person)]
        cards = []
        for row in assigned.itertuples(index=False):
            role = 'primary' if row.primary_annotator == person else 'secondary'
            trajectory = trajectories.get(str(row.event_id), pd.DataFrame())
            chart = ''
            if not trajectory.empty:
                lower = (pd.Timestamp(row.onset_date) - pd.Timedelta(days=14)).strftime('%Y-%m-%d')
                upper = (pd.Timestamp(row.end_date) + pd.Timedelta(days=7)).strftime('%Y-%m-%d')
                trajectory = trajectory[trajectory.date.between(lower, upper)]
                y = trajectory.article_count.to_numpy(float)
                baseline = trajectory.expected_baseline.to_numpy(float)
                maximum = max(1., float(np.nanmax(y)), float(np.nanmax(baseline)))
                width = 720 / max(1, len(y))
                shapes = []
                for i, value in enumerate(y):
                    x = 30 + i * width
                    if not np.isfinite(value):
                        shapes.append(f'<rect x="{x}" y="10" width="{width}" height="150" fill="#ddd"/>')
                    else:
                        height = value / maximum * 140
                        shapes.append(f'<rect x="{x}" y="{160-height}" width="{max(1,width-1)}" height="{height}" fill="#7199c6"/>')
                points = ' '.join(f'{30+(i+.5)*width},{160-v/maximum*140}' for i,v in enumerate(baseline) if np.isfinite(v))
                shapes.append(f'<polyline points="{points}" fill="none" stroke="#bf3737" stroke-width="2"/>')
                for i in sorted(set([0, len(y)//2, len(y)-1])):
                    if i >= 0 and len(y):
                        shapes.append(f'<text x="{30+i*width}" y="180" font-size="11">{trajectory.iloc[i].date}</text>')
                chart = '<svg viewBox="0 0 800 190">' + ''.join(shapes) + '</svg><p class="small">Cột xanh: số bài/ngày. Đường đỏ: mức nền kỳ vọng. Nền xám: ngày thiếu dữ liệu. Biểu đồ bắt đầu từ dữ liệu có sẵn của sự kiện.</p>'
            titles = ''.join('<li>'+html.escape(t.strip())+'</li>' for t in str(row.sample_article_titles).split(' || ') if t.strip())
            links = ''.join(f'<a target="_blank" rel="noopener" href="{html.escape(u.strip(), quote=True)}">Bài gốc {i+1}</a> ' for i,u in enumerate(str(row.sample_urls).split(' | ')) if u.strip().startswith(('http://','https://')))
            cards.append(f'<article data-id="{html.escape(str(row.trend_id))}" data-role="{role}"><h2>{html.escape(str(row.event_name))}</h2><p>Khoảng thẩm định: {row.onset_date} → {row.end_date}</p>{chart}<ul>{titles}</ul><p>{links}</p><label>Kết luận <select><option value="">Chưa chấm</option><option value="1">1 — Trend hợp lý</option><option value="0">0 — Báo động giả</option><option value="CHUA_RO">Chưa rõ</option></select></label><p><textarea placeholder="Lý do và bằng chứng"></textarea></p></article>')
        storage_key = hashlib.sha256((catalog_version + person + '|'.join(assigned.trend_id.astype(str))).encode()).hexdigest()
        script = """const cards=[...document.querySelectorAll('article')];
const key=KEY, person=PERSON;
try{const old=JSON.parse(localStorage.getItem(key)||'{}');cards.forEach(c=>{if(old[c.dataset.id]){c.querySelector('select').value=old[c.dataset.id][0];c.querySelector('textarea').value=old[c.dataset.id][1];}});}catch(e){}
document.addEventListener('change',()=>{const saved={};cards.forEach(c=>saved[c.dataset.id]=[c.querySelector('select').value,c.querySelector('textarea').value]);try{localStorage.setItem(key,JSON.stringify(saved));}catch(e){}});
document.querySelector('button').onclick=()=>{const q=x=>'"'+String(x).replaceAll('"','""')+'"';const rows=[['trend_id','annotator_id','annotation_role','label','note']];cards.forEach(c=>rows.push([c.dataset.id,person,c.dataset.role,c.querySelector('select').value,c.querySelector('textarea').value]));const blob=new Blob(['\\ufeff'+rows.map(r=>r.map(q).join(',')).join('\\r\\n')],{type:'text/csv;charset=utf-8'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=person+'_phase7_reviews.csv';a.click();};""".replace('KEY',json.dumps(storage_key)).replace('PERSON',json.dumps(person))
        page = '<!doctype html><meta charset="utf-8"><title>Thẩm định trend Phase 7</title><style>body{font:16px system-ui;max-width:1000px;margin:30px auto;padding:15px;background:#f4f6f9}article{background:white;padding:24px;margin:20px 0;border-radius:10px}h2{font-size:20px}svg{max-width:100%}.small{font-size:13px;color:#555}textarea{width:95%;height:65px}select,button{font:inherit;padding:8px}button{position:sticky;top:10px}</style>'
        page += f'<h1>Thẩm định trend — {html.escape(person)}</h1><p>{len(assigned)} lượt chấm độc lập. Đọc biểu đồ và bài gốc; kiểm tra cùng sự vụ, tăng đưa tin và lỗi gộp/tin định kỳ. Ghi lý do cho kết luận 0 hoặc chưa rõ. Bản này ẩn thứ hạng, điểm mô hình và nhãn người khác.</p><button>Tải kết quả CSV</button>' + ''.join(cards) + '<script>' + script + '</script>'
        (out_dir / f'review_{person}.html').write_text(page, encoding='utf-8')
        manifest[person] = {'primary':int(assigned.primary_annotator.eq(person).sum()), 'secondary':int(assigned.secondary_annotator.eq(person).sum()), 'total':len(assigned), 'page':f'review_{person}.html'}
    (out_dir / 'assignments.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    links = ''.join(f'<li><a href="review_{html.escape(p)}.html">{html.escape(p)} — {r["total"]} lượt</a></li>' for p,r in manifest.items())
    (out_dir / 'index.html').write_text('<!doctype html><meta charset="utf-8"><h1>Phase 7 — Hồ sơ thẩm định</h1><p>Chỉ giao trang cá nhân tương ứng cho từng người để giữ độc lập.</p><ul>'+links+'</ul>',encoding='utf-8')
    return manifest

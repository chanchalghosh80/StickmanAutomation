"""Builds a sleek dark-horror interactive studio dashboard at dashboard/index.html."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build() -> Path:
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    sched = json.loads((ROOT / "schedule" / "calendar_2months.json").read_text(encoding="utf-8"))

    # Detect existing rendered files / thumbnails
    items = sched["items"]
    for item in items:
        vp = ROOT / item.get("output_video", "")
        sp = ROOT / item.get("storyboard_path", "")
        tp = ROOT / "output" / "thumbnails" / f"{Path(item['storyboard_path']).stem}.png"
        item["has_storyboard"] = sp.exists()
        item["has_video"] = vp.exists()
        item["has_thumbnail"] = tp.exists()
        item["thumb_rel"] = f"../output/thumbnails/{tp.name}" if tp.exists() else ""
        item["video_rel"] = f"../{item['output_video'].replace(chr(92), '/')}" if vp.exists() else ""
        if vp.exists() and item["status"] == "planned":
            item["status"] = "rendered"

    payload = json.dumps({"config": config, "schedule": sched}, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{config['channel']['name']} — 2-Month Studio Dashboard</title>
<style>
  :root {{
    --bg: #080a0d;
    --panel: #11151b;
    --panel2: #171c24;
    --border: #252c38;
    --text: #eef2f6;
    --muted: #909bad;
    --zmb: #84cc16;
    --trp: #f59e0b;
    --hnt: #ef4444;
    --isl: #38bdf8;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: radial-gradient(circle at top right, #18121a 0%, var(--bg) 42%);
    color: var(--text);
    line-height: 1.5;
    padding: 24px;
  }}
  .wrap {{ max-width: 1320px; margin: 0 auto; }}
  header {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 16px; padding-bottom: 20px; border-bottom: 1px solid var(--border); margin-bottom: 22px;
  }}
  h1 {{ font-size: 28px; letter-spacing: 1px; }}
  h1 span {{ color: var(--hnt); }}
  .subtitle {{ color: var(--muted); font-size: 14px; margin-top: 4px; }}
  .stats {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 12px; margin-bottom: 22px;
  }}
  .stat {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 16px;
  }}
  .stat .label {{ font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; }}
  .stat .val {{ font-size: 28px; font-weight: 800; margin-top: 2px; }}
  .controls {{
    display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; align-items: center;
  }}
  select, input, button {{
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 9px 12px; font-size: 13px;
  }}
  input {{ min-width: 240px; flex: 1; }}
  button {{ cursor: pointer; font-weight: 600; }}
  button:hover {{ border-color: var(--hnt); }}
  .grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 14px;
  }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 15px; display: flex; flex-direction: column; gap: 9px;
    transition: transform .15s, border-color .15s;
  }}
  .card:hover {{ transform: translateY(-2px); border-color: #3d485c; }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; font-size: 12px; }}
  .badge {{
    padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; letter-spacing: .4px;
    text-transform: uppercase; border: 1px solid transparent;
  }}
  .badge.short {{ background: rgba(56,189,248,.12); color: #7dd3fc; border-color: rgba(56,189,248,.35); }}
  .badge.episode {{ background: rgba(239,68,68,.14); color: #fca5a5; border-color: rgba(239,68,68,.4); }}
  .pill-series {{ font-weight: 700; font-size: 11px; text-transform: uppercase; letter-spacing: .6px; }}
  .s-zombie {{ color: var(--zmb); }}
  .s-trapped {{ color: var(--trp); }}
  .s-haunted {{ color: var(--hnt); }}
  .s-island {{ color: var(--isl); }}
  .card h3 {{ font-size: 15px; line-height: 1.35; }}
  .hook {{ font-size: 12.5px; color: var(--muted); }}
  .meta {{ font-size: 12px; color: #b5bfd0; display: flex; justify-content: space-between; }}
  .thumb {{
    width: 100%; height: 155px; object-fit: cover; border-radius: 10px;
    border: 1px solid var(--border); background: #0a0c10;
  }}
  .cmd {{
    font-family: Consolas, monospace; font-size: 11px; background: #0a0d12;
    border: 1px solid var(--border); padding: 7px 9px; border-radius: 8px; color: #c7f9cc;
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
  }}
  .status-dot {{
    display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px;
  }}
  .st-planned {{ background: #64748b; }}
  .st-rendered {{ background: #22c55e; }}
  .st-uploaded, .st-scheduled {{ background: #38bdf8; }}
  .series-bar {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px; margin-bottom: 20px;
  }}
  .series-card {{
    background: var(--panel); border: 1px solid var(--border); border-left-width: 4px;
    border-radius: 10px; padding: 12px 14px; font-size: 13px;
  }}
  .toast {{
    position: fixed; bottom: 20px; right: 20px; background: #1e293b; color: #fff;
    padding: 10px 16px; border-radius: 10px; border: 1px solid var(--zmb);
    opacity: 0; pointer-events: none; transition: opacity .2s; font-size: 13px;
  }}
  .toast.show {{ opacity: 1; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1><span>STICKMAN</span> SURVIVAL FILES — Automation Studio</h1>
      <div class="subtitle">2-Month Horror &amp; Survival Content Engine · Jan 1 – Mar 1, 2027 · 1 Short Daily + 1 Episode Every Alternate Day</div>
    </div>
    <div id="channelTag" class="subtitle"></div>
  </header>

  <div class="stats" id="stats"></div>
  <div class="series-bar" id="seriesBar"></div>

  <div class="controls">
    <input id="search" type="text" placeholder="Search titles, hooks, or slot ID (e.g. S01, E03, Floor 13)..." />
    <select id="filterSeries">
      <option value="all">All 4 Series</option>
      <option value="zombie">Zombie Apocalypse</option>
      <option value="trapped">30 Days Trapped</option>
      <option value="haunted">Haunted House</option>
      <option value="island">Mysterious Island</option>
    </select>
    <select id="filterFormat">
      <option value="all">All Formats</option>
      <option value="short">Shorts (30–60s)</option>
      <option value="episode">Episodes (5–10m)</option>
    </select>
    <select id="filterWeek">
      <option value="all">All Weeks (1–9)</option>
    </select>
    <button onclick="resetFilters()">Reset</button>
  </div>

  <div class="grid" id="grid"></div>
</div>
<div class="toast" id="toast">Copied command!</div>

<script>
const DATA = {payload};
const items = DATA.schedule.items;
const seriesCfg = DATA.config.series;

document.getElementById('channelTag').textContent = DATA.config.channel.handle + ' · TZ: ' + DATA.config.channel.default_upload_timezone;

const renderedCount = items.filter(i => i.has_video || i.status === 'rendered').length;
const sbCount = items.filter(i => i.has_storyboard).length;
document.getElementById('stats').innerHTML = [
  ['Total Videos (60d)', items.length, '#fff'],
  ['Shorts (30–60s)', DATA.schedule.total_shorts, '#38bdf8'],
  ['Episodes (5–10m)', DATA.schedule.total_episodes, '#ef4444'],
  ['Storyboards Ready', sbCount + ' / ' + items.length, '#f59e0b'],
  ['Rendered MP4s', renderedCount + ' / ' + items.length, '#84cc16'],
].map(([l, v, c]) => `<div class="stat"><div class="label">${{l}}</div><div class="val" style="color:${{c}}">${{v}}</div></div>`).join('');

document.getElementById('seriesBar').innerHTML = Object.entries(seriesCfg).map(([k, s]) => {{
  const cnt = items.filter(i => i.series === k).length;
  const eps = items.filter(i => i.series === k && i.format === 'episode').length;
  return `<div class="series-card" style="border-left-color:${{s.accent}}">
    <strong style="color:${{s.accent}}">${{s.short_label}}</strong><br/>
    <span style="color:var(--muted)">${{s.name}} · ${{cnt}} videos (${{eps}} Eps + ${{cnt-eps}} Shorts)</span>
  </div>`;
}}).join('');

const weeks = [...new Set(items.map(i => i.week))];
const weekSel = document.getElementById('filterWeek');
weeks.forEach(w => {{
  const opt = document.createElement('option');
  opt.value = w;
  opt.textContent = 'Week ' + w;
  weekSel.appendChild(opt);
}});

function toast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 1600);
}}

function copyCmd(txt) {{
  navigator.clipboard?.writeText(txt);
  toast('Copied: ' + txt);
}}

function resetFilters() {{
  document.getElementById('search').value = '';
  document.getElementById('filterSeries').value = 'all';
  document.getElementById('filterFormat').value = 'all';
  document.getElementById('filterWeek').value = 'all';
  render();
}}

function render() {{
  const q = document.getElementById('search').value.trim().toLowerCase();
  const fs = document.getElementById('filterSeries').value;
  const ff = document.getElementById('filterFormat').value;
  const fw = document.getElementById('filterWeek').value;

  const filtered = items.filter(it => {{
    if (fs !== 'all' && it.series !== fs) return false;
    if (ff !== 'all' && it.format !== ff) return false;
    if (fw !== 'all' && String(it.week) !== fw) return false;
    if (q && !(it.title + ' ' + it.hook + ' ' + it.id + ' ' + it.series_name).toLowerCase().includes(q)) return false;
    return true;
  }});

  document.getElementById('grid').innerHTML = filtered.map(it => {{
    const cmd = `python run_batch.py --slot ${{it.id}}`;
    const thumbHtml = it.has_thumbnail
      ? `<img class="thumb" src="${{it.thumb_rel}}" alt="${{it.id}}" />`
      : '';
    const watchHtml = it.has_video
      ? `<a href="${{it.video_rel}}" target="_blank" style="color:#84cc16;font-size:12px;text-decoration:none;font-weight:700">▶ Open MP4</a>`
      : `<span style="color:var(--muted);font-size:12px">${{it.has_storyboard ? 'Storyboard ready' : 'Needs script'}}</span>`;
    return `<div class="card">
      <div class="card-top">
        <span class="pill-series s-${{it.series}}">${{it.id}} · ${{seriesCfg[it.series].short_label}}</span>
        <span class="badge ${{it.format}}">${{it.format === 'episode' ? 'EPISODE ' + it.target_duration_label : 'SHORT ' + it.target_duration_label}}</span>
      </div>
      ${{thumbHtml}}
      <h3>${{it.title}}</h3>
      <div class="hook">“${{it.hook}}”</div>
      <div class="meta">
        <span>${{it.date}} (${{it.weekday}}) · ${{it.upload_time}}</span>
        <span><span class="status-dot st-${{it.status}}"></span>${{it.status}}</span>
      </div>
      <div class="meta">${{watchHtml}}<span>Week ${{it.week}} · Day ${{it.day_number}}</span></div>
      <div class="cmd"><span>${{cmd}}</span><button style="padding:3px 7px;font-size:11px" onclick="copyCmd('${{cmd}}')">Copy</button></div>
    </div>`;
  }}).join('');
}}

['search', 'filterSeries', 'filterFormat', 'filterWeek'].forEach(id =>
  document.getElementById(id).addEventListener('input', render)
);
render();
</script>
</body>
</html>
"""
    out = ROOT / config["paths"]["dashboard_dir"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"Built dashboard -> {out}")
    return out


if __name__ == "__main__":
    build()

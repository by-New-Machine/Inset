"""Backward-compatible Intelligent UI v1 renderer with hardened CSP and escaping."""

from __future__ import annotations

import math
from typing import Any

from .io_safe import esc, safe_json

CSP_HEADER = (
    "default-src 'none'; style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
)

CSS_V1 = """\
  :root {
    color-scheme: dark;
    --bg: #070807;
    --shell: #0c0d0c;
    --stage: #111211;
    --frame-border: rgba(255, 255, 255, 0.08);
    --border-in: rgba(255, 255, 255, 0.06);
    --hair: rgba(255, 255, 255, 0.08);
    --text: #ededeb;
    --muted: #a2a29d;
    --dim: rgba(237, 237, 235, 0.25);
    --dot-off: rgba(237, 237, 235, 0.14);
    --accent: #1a8cff;
    --accent-soft: rgba(26, 140, 255, 0.08);
    --accent-line: rgba(26, 140, 255, 0.42);
    --corner: rgba(26, 140, 255, 0.55);
    --mono: var(--font-mono, Menlo, ui-monospace, monospace);
    --sans: var(--font-sans, -apple-system, system-ui, sans-serif);
    --ease: cubic-bezier(0.22, 1, 0.36, 1);
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--mono);
    font-size: 12.5px;
    line-height: 1.6;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }
  .frame {
    margin: 4px;
    background: var(--stage);
    border: 1px solid var(--frame-border);
    border-radius: 16px;
    overflow: hidden;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 16px;
    padding: 20px 24px 0;
  }
  .bracket {
    color: var(--accent);
    letter-spacing: 0.1em;
    font-size: 11.5px;
    font-weight: 500;
    user-select: none;
  }
  .hint { font-size: 11px; color: var(--dim); user-select: none; }
  .body { padding: 18px 24px 22px; }
  .view { display: none; }
  .view.active { display: block; }
  .sc-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 14px;
    margin-bottom: 18px;
    font-size: 11.5px;
  }
  .sc-k { color: var(--dim); }
  .sc-btn {
    border: 0;
    background: none;
    padding: 1px 0;
    font: inherit;
    color: var(--muted);
    cursor: pointer;
    border-bottom: 1px solid transparent;
    transition: color 160ms var(--ease), border-color 160ms var(--ease);
  }
  .sc-btn.active { color: var(--accent); border-bottom-color: var(--accent); }
  .arch-stage {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) 54px minmax(0, 0.95fr);
    align-items: center;
  }
  .conn-svg { width: 100%; height: 170px; overflow: visible; pointer-events: none; }
  .rows { display: flex; flex-direction: column; }
  .row {
    display: grid;
    grid-template-columns: 22px 1fr;
    align-items: baseline;
    padding: 5px 4px;
    border: 0;
    border-top: 1px dotted transparent;
    border-bottom: 1px dotted transparent;
    background: none;
    color: var(--dim);
    font: inherit;
    text-align: left;
    cursor: pointer;
    width: 100%;
    transition: color 180ms var(--ease), border-color 180ms var(--ease);
  }
  .row-n { font-size: 11px; color: var(--dim); user-select: none; }
  .row.secondary { color: var(--muted); }
  .row.active {
    color: var(--text);
    background: var(--accent-soft);
    border-top-color: var(--accent-line);
    border-bottom-color: var(--accent-line);
  }
  .row.active .row-n, .row.active .row-hl { color: var(--accent); }
  .readout { display: flex; flex-direction: column; gap: 13px; min-width: 0; }
  .ro-title {
    font-family: var(--sans);
    font-size: 15px;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--text);
    line-height: 1.25;
  }
  .ro-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .matrix { display: flex; flex-direction: column; gap: 6px; }
  .m-row { display: grid; grid-template-columns: 60px 1fr; align-items: center; gap: 10px; }
  .m-k { font-size: 11px; color: var(--muted); }
  .m-dots { display: flex; align-items: center; gap: 7px; }
  .dot {
    width: 7px;
    height: 7px;
    border-radius: 1.5px;
    background: var(--dot-off);
    transform: scale(0.4);
    transition: transform 200ms var(--ease), background-color 200ms var(--ease);
  }
  .dot.on { background: var(--accent); transform: scale(1); }
  .ro-note {
    font-family: var(--sans);
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--muted);
    margin: 0;
  }
  .split-grid { display: grid; grid-template-columns: 1fr 1px 1fr; align-items: stretch; }
  .split-div { background: var(--hair); }
  .split-col {
    padding: 4px 18px 4px 0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 14px;
    min-width: 0;
  }
  .split-col.right { padding: 4px 0 4px 18px; }
  .split-tag { font-size: 11px; letter-spacing: 0.06em; color: var(--dim); margin-bottom: 8px; }
  .split-col.right .split-tag { color: var(--accent); }
  .split-lines { display: flex; flex-direction: column; gap: 4px; font-size: 12px; overflow-wrap: anywhere; }
  .split-col .split-lines { color: var(--muted); }
  .split-col.right .split-lines { color: var(--text); }
  .split-cap { padding-top: 10px; border-top: 1px dotted var(--hair); font-size: 11px; color: var(--muted); }
  .bp-box { padding: 4px 0; }
  .table-wrap { overflow-x: auto; overscroll-behavior-x: contain; }
  .bp-flow {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: center;
    gap: 14px 18px;
    padding: 12px 0;
  }
  .bp-step { display: flex; flex-direction: column; align-items: center; gap: 8px; min-width: 72px; }
  .bp-bars { display: flex; align-items: flex-end; gap: 3px; height: 24px; }
  .bp-bar { width: 7px; background: var(--accent); border-radius: 1px; }
  .bp-label { font-size: 12px; color: var(--text); }
  .bp-arrow { color: var(--dim); letter-spacing: 0.2em; font-size: 11px; user-select: none; }
  .bp-formulas {
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px dotted var(--hair);
    text-align: center;
    color: var(--muted);
    font-size: 12px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .em-table { width: 100%; border-collapse: collapse; font-size: 12px; }
  .em-table th {
    font-weight: 400;
    color: var(--muted);
    padding: 6px 8px 10px;
    border-bottom: 1px dashed var(--hair);
  }
  .em-table td { padding: 6px 8px; color: var(--text); }
  .em-table tr.total td {
    padding-top: 10px;
    border-top: 1px dashed var(--hair);
    color: var(--accent);
  }
  .em-table .r { text-align: right; }
  .em-table .l { text-align: left; }
  .dock {
    border-top: 1px solid var(--hair);
    padding: 10px 20px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    background: var(--shell);
  }
  .dock-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font-size: 12px; }
  .dock-btn {
    border: 0;
    background: none;
    padding: 2px 0;
    font: inherit;
    color: var(--muted);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: color 160ms var(--ease);
  }
  .dock-btn[aria-selected="true"] { color: var(--text); }
  .dock-ind {
    width: 5px;
    height: 5px;
    border-radius: 1px;
    background: var(--dot-off);
    transition: background-color 160ms var(--ease);
  }
  .dock-btn[aria-selected="true"] .dock-ind { background: var(--accent); }
  .dock-sep { color: var(--hair); user-select: none; }
  .dock-meta { font-size: 11px; color: var(--muted); }
  .dock-meta span { color: var(--dim); }
  @media (hover: hover) and (pointer: fine) {
    .sc-btn:hover { color: var(--text); }
    .row:hover { color: var(--muted); }
    .dock-btn:hover { color: var(--text); }
  }
  @media (max-width: 600px) {
    .head { padding: 16px 18px 0; }
    .body { padding: 14px 18px 20px; }
    .arch-stage { grid-template-columns: 1fr; gap: 18px; }
    .conn-svg { display: none; }
    .split-grid { grid-template-columns: 1fr; gap: 16px; }
    .split-div { height: 1px; width: 100%; }
    .split-col, .split-col.right { padding: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { transition: none !important; }
  }
"""


def _render_interactive(view: dict[str, Any], vid: str) -> str:
    scenarios = view.get("scenarios") or []
    items = view.get("items") or []
    sc_html = ""
    if scenarios:
        btns = [
            f'<button class="{"sc-btn active" if idx == 0 else "sc-btn"}" data-sc="{esc(sc.get("id", f"sc{idx}"))}">'
            f'{esc(sc.get("label", sc.get("id", f"sc{idx}")))}</button>'
            for idx, sc in enumerate(scenarios)
        ]
        sc_html = f'<div class="sc-bar" data-scbar="{esc(vid)}"><span class="sc-k">route</span>{"".join(btns)}</div>'

    row_btns = []
    for idx, item in enumerate(items):
        iid = str(item.get("id", f"item{idx}"))
        cls = "row active" if idx == 0 else "row"
        accent = f': <span class="row-hl">{esc(item.get("accent", ""))}</span>' if item.get("accent") else ""
        row_btns.append(
            f'<button class="{cls}" data-item="{esc(iid)}">'
            f'<span class="row-n">{idx + 1}</span>'
            f'<span>{esc(item.get("key", iid))}{accent}</span>'
            f"</button>"
        )

    return (
        f'{sc_html}<div class="arch-stage" data-istage="{esc(vid)}">'
        f'<div class="rows">{"".join(row_btns)}</div>'
        f'<svg class="conn-svg">'
        f'<line class="conn-line" x1="4" y1="60" x2="48" y2="60" stroke="var(--accent)" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2 3" />'
        f'<circle class="conn-l" cx="4" cy="60" r="2.5" fill="var(--accent)" />'
        f'<circle class="conn-r" cx="48" cy="60" r="2.5" fill="var(--accent)" />'
        f"</svg>"
        f'<div class="readout">'
        f'<div><div class="ro-title"></div><div class="ro-sub"></div></div>'
        f'<div class="matrix"></div><p class="ro-note"></p>'
        f"</div></div>"
    )


def _render_diff(view: dict[str, Any]) -> str:
    before = view.get("before") if isinstance(view.get("before"), dict) else {}
    after = view.get("after") if isinstance(view.get("after"), dict) else {}

    def col_html(side: dict[str, Any], right: bool) -> str:
        cls = "split-col right" if right else "split-col"
        lines = "".join(f"<div>{esc(line)}</div>" for line in (side.get("lines") or []))
        cap = f'<div class="split-cap">{esc(side["caption"])}</div>' if side.get("caption") else ""
        return (
            f'<div class="{cls}">'
            f'<div><div class="split-tag">{esc(side.get("tag", ""))}</div>'
            f'<div class="split-lines">{lines}</div></div>{cap}</div>'
        )

    return f'<div class="split-grid">{col_html(before, False)}<div class="split-div"></div>{col_html(after, True)}</div>'


def _render_table(view: dict[str, Any]) -> str:
    cols = view.get("columns") or []
    align = view.get("align") or ["left"] + ["right"] * max(0, len(cols) - 1)
    rows = view.get("rows") or []
    total = view.get("total")

    def cell_cls(i: int) -> str:
        return "r" if (align[i] if i < len(align) else "left") == "right" else "l"

    ths = "".join(f'<th class="{cell_cls(i)}">{esc(c)}</th>' for i, c in enumerate(cols))
    trs = [
        f'<tr>{"".join(f"<td class={chr(34)}{cell_cls(i)}{chr(34)}>{esc(v)}</td>" for i, v in enumerate(row))}</tr>'
        for row in rows
    ]
    if total:
        tds = "".join(f'<td class="{cell_cls(i)}">{esc(v)}</td>' for i, v in enumerate(total))
        trs.append(f'<tr class="total">{tds}</tr>')

    return (
        f'<div class="bp-box table-wrap">'
        f'<table class="em-table"><thead><tr>{ths}</tr></thead><tbody>{"".join(trs)}</tbody></table>'
        f"</div>"
    )


def _bar_height(val: Any) -> int:
    try:
        fv = float(val)
        return max(2, min(24, round(fv * 2))) if math.isfinite(fv) else 2
    except (TypeError, ValueError, OverflowError):
        return 2


def _render_blueprint(view: dict[str, Any]) -> str:
    steps = view.get("steps") or []
    formulas = view.get("formulas") or []
    parts = []
    for idx, step in enumerate(steps):
        if idx > 0:
            parts.append('<span class="bp-arrow">- - - &#9654;</span>')
        bars = step.get("bars") or []
        bars_html = (
            f'<div class="bp-bars">{"".join(f"<span class={chr(34)}bp-bar{chr(34)} style={chr(34)}height:{_bar_height(v)}px{chr(34)}></span>" for v in bars)}</div>'
            if bars
            else ""
        )
        parts.append(f'<div class="bp-step">{bars_html}<div class="bp-label">{esc(step.get("label", ""))}</div></div>')
    f_html = f'<div class="bp-formulas">{"".join(f"<div>{esc(f)}</div>" for f in formulas)}</div>' if formulas else ""
    return f'<div class="bp-box"><div class="bp-flow">{"".join(parts)}</div>{f_html}</div>'


def _norm_interactive(view: dict[str, Any]) -> dict[str, Any]:
    norm_items = [
        {**it, "id": str(it.get("id", f"item{i}"))}
        for i, it in enumerate(view.get("items") or [])
    ]
    norm_scenarios = [
        {
            **sc,
            "id": str(sc.get("id", f"sc{i}")),
            "primary": str(sc.get("primary", "")),
            "secondary": [str(x) for x in (sc.get("secondary") or [])],
        }
        for i, sc in enumerate(view.get("scenarios") or [])
    ]
    return {**view, "items": norm_items, "scenarios": norm_scenarios}


def _v1_script() -> str:
    return """\
const PAYLOAD = JSON.parse(document.getElementById("iui-v1-data").textContent || "{}");
const I_DATA = Object.assign(Object.create(null), PAYLOAD.interactive);
const V_META = Object.assign(Object.create(null), PAYLOAD.meta);

function makeDots(el, val) {
  el.replaceChildren();
  const n = Math.max(0, Math.min(10, Number(val) || 0));
  for (let i = 0; i < 10; i++) {
    const d = document.createElement("span");
    d.className = "dot" + (i < n ? " on" : "");
    el.appendChild(d);
  }
}

function updateConn(stage) {
  const row = stage.querySelector(".row.active");
  const mat = stage.querySelector(".matrix");
  const svg = stage.querySelector(".conn-svg");
  if (!row || !mat || !svg) return;
  const s = svg.getBoundingClientRect();
  if (!s.width || !s.height) return;
  const r = row.getBoundingClientRect();
  const m = mat.getBoundingClientRect();
  const x1 = 4, x2 = Math.round(s.width - 6);
  const y1 = Math.round(r.top + r.height / 2 - s.top);
  const y2 = Math.round(m.top + m.height / 2 - s.top);
  const line = svg.querySelector(".conn-line");
  const cl = svg.querySelector(".conn-l");
  const cr = svg.querySelector(".conn-r");
  line.setAttribute("x1", x1); line.setAttribute("y1", y1);
  line.setAttribute("x2", x2); line.setAttribute("y2", y2);
  cl.setAttribute("cx", x1); cl.setAttribute("cy", y1);
  cr.setAttribute("cx", x2); cr.setAttribute("cy", y2);
}

function findByData(attr, val) {
  return Array.from(document.querySelectorAll("[" + attr + "]")).find(el => el.getAttribute(attr) === val) || null;
}

function bindInteractive(vid) {
  const data = I_DATA[vid];
  const stage = findByData("data-istage", vid);
  if (!data || !stage) return;
  const byId = new Map(data.items.map(it => [String(it.id), it]));
  const rows = Array.from(stage.querySelectorAll(".row"));
  const scBar = findByData("data-scbar", vid);
  const scBtns = scBar ? Array.from(scBar.querySelectorAll(".sc-btn")) : [];

  function selectItem(id, secondary = []) {
    const it = byId.get(String(id)) || data.items[0];
    if (!it) return;
    const activeId = String(it.id);
    const secSet = new Set((secondary || []).map(String));
    rows.forEach(r => {
      r.classList.toggle("active", r.dataset.item === activeId);
      r.classList.toggle("secondary", secSet.has(r.dataset.item));
    });
    stage.querySelector(".ro-title").textContent = it.title || it.key || "";
    stage.querySelector(".ro-sub").textContent = it.subtitle || "";
    stage.querySelector(".ro-note").textContent = it.note || "";
    const mat = stage.querySelector(".matrix");
    mat.replaceChildren();
    (it.metrics || []).forEach(m => {
      const mr = document.createElement("div");
      mr.className = "m-row";
      const k = document.createElement("span");
      k.className = "m-k";
      k.textContent = m.label || "";
      const dots = document.createElement("div");
      dots.className = "m-dots";
      makeDots(dots, m.value);
      mr.appendChild(k);
      mr.appendChild(dots);
      mat.appendChild(mr);
    });
    requestAnimationFrame(() => updateConn(stage));
  }

  rows.forEach(r => r.addEventListener("click", () => {
    scBtns.forEach(b => b.classList.remove("active"));
    selectItem(r.dataset.item);
  }));
  scBtns.forEach(b => b.addEventListener("click", () => {
    scBtns.forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    const sc = (data.scenarios || []).find(s => String(s.id) === b.dataset.sc);
    if (sc) selectItem(sc.primary, sc.secondary || []);
  }));

  if (data.scenarios && data.scenarios.length) {
    selectItem(data.scenarios[0].primary, data.scenarios[0].secondary || []);
  } else if (data.items.length) {
    selectItem(data.items[0].id);
  }
}

Object.keys(I_DATA).forEach(bindInteractive);
const dockBtns = Array.from(document.querySelectorAll(".dock-btn"));
dockBtns.forEach(b => b.addEventListener("click", () => {
  const vid = b.dataset.view;
  dockBtns.forEach(x => x.setAttribute("aria-selected", String(x === b)));
  document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.dataset.viewId === vid));
  if (Object.prototype.hasOwnProperty.call(V_META, vid)) {
    document.getElementById("bracket").textContent = V_META[vid][0];
    document.getElementById("hint").textContent = V_META[vid][1];
  }
  const stage = findByData("data-istage", vid);
  if (stage) requestAnimationFrame(() => updateConn(stage));
}));
window.addEventListener("resize", () => {
  document.querySelectorAll(".view.active [data-istage]").forEach(updateConn);
});
"""


def render_v1(spec: dict[str, Any]) -> str:
    title = spec.get("title") or "Inset"
    hint = spec.get("hint") or ""
    footer = spec.get("footer") or ""
    footer_meta = spec.get("footer_meta") or ""
    views = spec["views"]

    view_sections: list[str] = []
    dock_buttons: list[str] = []
    interactive_data: dict[str, Any] = {}
    view_meta: dict[str, list[str]] = {}

    for idx, v in enumerate(views):
        vid = v["id"]
        label = str(v.get("label") or vid)
        kind = v["kind"]
        view_meta[vid] = [f"[ {v.get('bracket') or title} ]", str(v.get("hint") or hint)]
        if kind == "interactive":
            v_norm = _norm_interactive(v)
            inner = _render_interactive(v_norm, vid)
            interactive_data[vid] = {"items": v_norm["items"], "scenarios": v_norm["scenarios"]}
        elif kind == "diff":
            inner = _render_diff(v)
        elif kind == "table":
            inner = _render_table(v)
        else:
            inner = _render_blueprint(v)

        view_sections.append(f'<section class="view{" active" if idx == 0 else ""}" data-view-id="{esc(vid)}">{inner}</section>')
        if len(views) > 1:
            if idx > 0:
                dock_buttons.append('<span class="dock-sep">|</span>')
            dock_buttons.append(
                f'<button class="dock-btn" role="tab" aria-selected="{"true" if idx == 0 else "false"}" data-view="{esc(vid)}">'
                f'<span class="dock-ind"></span>{esc(label)}</button>'
            )

    dock_left = f'<div class="dock-tabs" role="tablist">{"".join(dock_buttons)}</div>' if dock_buttons else "<div></div>"
    meta_suffix = f" <span>· {esc(footer_meta)}</span>" if footer_meta else ""
    dock_right = f'<div class="dock-meta">{esc(footer)}{meta_suffix}</div>' if (footer or footer_meta) else ""
    dock_html = f'<div class="dock">{dock_left}{dock_right}</div>' if (dock_buttons or footer or footer_meta) else ""
    first_bracket, first_hint = view_meta[views[0]["id"]]
    data_json = safe_json({"interactive": interactive_data, "meta": view_meta})

    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8" />
<meta name="color-scheme" content="dark" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta http-equiv="Content-Security-Policy" content="{CSP_HEADER}" />
<title>{esc(title)}</title>
<style>
{CSS_V1}
</style>
</head>
<body>
<div class="frame">
  <div class="head">
    <div class="bracket" id="bracket">{esc(first_bracket)}</div>
    <div class="hint" id="hint">{esc(first_hint)}</div>
  </div>
  <div class="body">
    {"".join(view_sections)}
  </div>
  {dock_html}
</div>
<script type="application/json" id="iui-v1-data">{data_json}</script>
<script>
{_v1_script()}
</script>
</body>
</html>
"""

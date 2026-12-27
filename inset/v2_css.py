"""Shared typography, technical drawings and controls for Intelligent UI v2."""

from __future__ import annotations

from .v2_css_lab import (
    EASE_CSS,
    LAB_CSS,
    LIST_LAB_CSS,
    PLAYBACK_CSS,
    RADII_CSS,
    SPRING_CSS,
)

V2_CSS_BASE = """\
  :root {
    color-scheme: dark;
    --background: #111110;
    --foreground: #ededeb;
    --accent: #1a8cff;
    --ink: var(--foreground);
    --blue: var(--accent);
    --muted-ink: color-mix(in srgb, var(--ink) 58%, transparent);
    --dim-ink: color-mix(in srgb, var(--ink) 32%, transparent);
    --hair: color-mix(in srgb, var(--ink) 11%, transparent);
    --cell-off: color-mix(in srgb, var(--ink) 14%, transparent);
    --stage-tint: color-mix(in srgb, var(--ink) 2.5%, transparent);
    --blue-soft: color-mix(in srgb, var(--blue) 13%, transparent);
    --blue-line: color-mix(in srgb, var(--blue) 46%, transparent);
    --mono: var(--font-mono, Menlo, ui-monospace, monospace);
    --sans: var(--font-sans, -apple-system, BlinkMacSystemFont, system-ui, sans-serif);
    --plot-paper: var(--background);
    --ink-secondary: color-mix(in srgb, var(--ink) 32%, var(--muted-ink));
    --focus-ink: color-mix(in srgb, var(--blue) 78%, var(--ink));
    --panel: #151517;
    --hovered: color-mix(in srgb, var(--ink) 4%, transparent);
    --picked: color-mix(in srgb, var(--ink) 9%, transparent);
    --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
    --control-radius: 10px;
    --inset-radius: calc(var(--control-radius) - 3px);
  }
  @media (prefers-contrast: more) {
    :root {
      --hair: color-mix(in srgb, var(--ink) 36%, transparent);
      --muted-ink: color-mix(in srgb, var(--ink) 80%, transparent);
      --dim-ink: color-mix(in srgb, var(--ink) 60%, transparent);
    }
  }
  @media (prefers-reduced-transparency: reduce) {
    :root {
      --stage-tint: transparent;
      --blue-soft: color-mix(in srgb, var(--blue) 16%, transparent);
    }
  }
  * { box-sizing: border-box; }
  html {
    font-size: max(16px, 100%);
    -webkit-tap-highlight-color: transparent;
    -webkit-text-size-adjust: 100%;
  }
  html, body {
    margin: 0;
    padding: 0;
    background: transparent;
    color: var(--ink);
    font-family: var(--mono);
    line-height: 1.55;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }
  body { font-size: 0.78125rem; }
  button, [role="tab"], [role="option"], [role="slider"], [role="switch"] {
    touch-action: manipulation;
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
  }
  .iui-root { display: flex; flex-direction: column; gap: 16px; min-width: 0; padding: 1px; overflow-x: clip; }
  .iui-hidden { display: none !important; }
  .iui-stack { display: flex; min-width: 0; }
  .iui-stack.dir-vertical { flex-direction: column; }
  .iui-stack.dir-horizontal { flex-direction: row; flex-wrap: wrap; align-items: center; }
  .iui-stack.dir-horizontal.no-wrap { flex-wrap: nowrap; }
  .iui-stack.align-between { justify-content: space-between; }
  .iui-stack.align-end { justify-content: flex-end; }
  .iui-stack.align-center { justify-content: center; }
  .gap-sm { gap: 8px; }
  .gap-md { gap: 14px; }
  .gap-lg { gap: 16px 22px; }
  .iui-grid { display: grid; min-width: 0; align-items: start; }
  .iui-grid.cols-1 { grid-template-columns: minmax(0, 1fr); }
  .iui-grid.cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .iui-grid.cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .iui-grid.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .iui-grid > *, .iui-stack > * { min-width: 0; }
"""

# Shared selectors are included if any of their consumers are present.
_WIDGET_STYLES = (
    ({"Lab"}, LAB_CSS),
    ({"radii"}, RADII_CSS),
    ({"Playback"}, PLAYBACK_CSS),
    ({"spring"}, SPRING_CSS),
    ({"ease"}, EASE_CSS),
    ({"Topbar", "Badge", "Tabs"}, """\
  /* Topbar & badges */
  .topbar, .tabs-heading {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 14px;
  }
  .topbar { padding-block: 2px 6px; }
  .topbar-left {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    min-width: 0;
  }
  .topbar-left:only-child { flex: 1; justify-content: space-between; }
  .topbar-left:only-child .badge { order: 1; }
  .bracket:empty { display: none; }
  .bracket {
    margin: 0;
    color: var(--ink);
    letter-spacing: -0.022em;
    font: 600 1.125rem/1.35 var(--sans);
    overflow-wrap: anywhere;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    font-size: 0.75rem;
    letter-spacing: 0.06em;
    padding: 2px 7px;
    border-radius: var(--inset-radius);
    border: 1px solid var(--hair);
    color: var(--ink-secondary);
    max-width: 100%;
    overflow-wrap: anywhere;
    transition: color 140ms var(--ease-out), border-color 140ms var(--ease-out), background-color 140ms var(--ease-out);
  }
  .badge.tone-sim, .badge.tone-estimate {
    border-style: dashed;
    color: var(--ink);
  }
  .topbar-left .badge {
    gap: 8px;
    color: var(--muted-ink);
    font-family: var(--sans);
    padding: 0;
    border: 0;
    letter-spacing: 0;
  }
"""),
    ({"Tabs", "SegmentedControl"}, """\
  [role="tabpanel"]:focus-visible { outline: 1px solid var(--blue-line); outline-offset: -1px; border-radius: var(--inset-radius); }
  .seg {
    position: relative;
    display: inline-flex;
    flex-wrap: nowrap;
    max-width: 100%;
    overflow-x: auto;
    overscroll-behavior-x: contain;
    padding: 2px;
    border: 1px solid var(--hair);
    border-radius: var(--control-radius);
    background: var(--stage-tint);
    isolation: isolate;
  }
  .seg-pill {
    position: absolute;
    top: 2px;
    left: 0;
    height: calc(100% - 4px);
    border-radius: var(--inset-radius);
    background: var(--picked);
    pointer-events: none;
    z-index: 0;
    opacity: 0;
    transition: opacity 120ms var(--ease-out);
  }
  .seg-pill.ready { opacity: 1; }
  .seg-btn {
    position: relative;
    z-index: 1;
    border: 0;
    background: transparent;
    color: var(--ink-secondary);
    font: 500 0.8125rem/1.5 var(--sans);
    padding: 6px 12px;
    border-radius: var(--inset-radius);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    white-space: nowrap;
    transition: color 140ms var(--ease-out), transform 100ms var(--ease-out);
  }
  .seg-btn::before { content: ""; position: absolute; inset: -8px 0; }
  .seg-btn:active { transform: scale(0.97); }
  .seg-btn:is([aria-selected="true"], [aria-checked="true"]) { color: var(--ink); }
  .px-dot {
    width: 5px;
    height: 5px;
    background: var(--dim-ink);
    border-radius: 50%;
    display: inline-block;
    flex-shrink: 0;
    transition: background-color 140ms var(--ease-out);
  }
  .seg-btn[aria-selected="true"] .px-dot { background: var(--blue); }
  @media (max-width: 360px) {
    .seg:has(.seg-btn:nth-of-type(4)) .px-dot { display: none; }
    .seg:has(.seg-btn:nth-of-type(4)) .seg-btn { padding-inline: 5px; }
  }
"""),
    (set(), """\
  /* Focus ring across all interactive elements */
  .seg-btn:focus-visible, .node:focus-visible, .mini-btn:focus-visible,
  .preset-btn:focus-visible, .trk:focus-visible, .plot-svg:focus-visible,
  .toggle-btn:focus-visible, .flashcard:focus-visible, .tbl-sort:focus-visible {
    outline: 2px solid var(--blue);
    outline-offset: 2px;
  }
"""),
    ({"Stage"}, """\
  /* The drawing frame and registration marks share a single square corner. */
  .stage-canvas {
    position: relative;
    padding: 16px;
    border: 1px solid var(--hair);
    border-radius: 0;
    background: var(--stage-tint);
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }
  .corner {
    position: absolute;
    width: 9px;
    height: 9px;
    pointer-events: none;
    border-color: var(--blue);
    border-style: solid;
    border-width: 0;
    opacity: 0.72;
  }
  .corner.tl { top: -1px; left: -1px; border-top-width: 1px; border-left-width: 1px; }
  .corner.tr { top: -1px; right: -1px; border-top-width: 1px; border-right-width: 1px; }
  .corner.bl { bottom: -1px; left: -1px; border-bottom-width: 1px; border-left-width: 1px; }
  .corner.br { bottom: -1px; right: -1px; border-bottom-width: 1px; border-right-width: 1px; }
  .stage-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    font-size: 0.75rem;
    letter-spacing: 0.02em;
    color: var(--ink-secondary);
  }
"""),
    ({"PixelCanvas", "CopyButton", "Toggle"}, """\
  /* Zero-CLS dual-label mini button & Toggle */
  .mini-btn, .toggle-btn {
    position: relative;
    border: 1px solid var(--hair);
    background: transparent;
    color: var(--ink-secondary);
    font: 500 0.8125rem/1.5 var(--sans);
    padding: 5px 10px;
    border-radius: var(--inset-radius);
    cursor: pointer;
    overflow-wrap: anywhere;
    max-width: 100%;
    display: inline-grid;
    place-items: center;
    transition: color 140ms var(--ease-out), border-color 140ms var(--ease-out), transform 100ms var(--ease-out);
  }
  .mini-btn::before, .toggle-btn::before { content: ""; position: absolute; inset: -10px 0; }
  .mini-btn:active, .toggle-btn:active { transform: scale(0.97); }
  .dual-slot { grid-area: 1 / 1; }
  .dual-slot.off { visibility: hidden; pointer-events: none; }
  .toggle-btn[aria-checked="true"] {
    border-color: var(--blue-line);
    color: var(--blue);
    background: var(--blue-soft);
  }
"""),
    ({"PixelNodes", "PixelIcon"}, """\
  /* PixelNodes + PixelIcon */
  .pipe-wrap { position: relative; isolation: isolate; min-width: 0; container: pipeline / inline-size; }
  .pipe-glider {
    position: absolute;
    top: 0;
    left: 0;
    border-radius: var(--control-radius);
    background: var(--picked);
    border: 1px solid var(--hair);
    pointer-events: none;
    z-index: 0;
    opacity: 0;
    transition: opacity 120ms var(--ease-out);
  }
  .pipe-glider.ready { opacity: 1; }
  .pipe-grid {
    position: relative;
    z-index: 1;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(108px, 1fr));
    gap: 10px;
  }
  .node {
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink-secondary);
    font: inherit;
    padding: 10px 8px;
    border-radius: var(--control-radius);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 7px;
    text-align: center;
    min-width: 0;
    transition: opacity 140ms var(--ease-out), color 140ms var(--ease-out), transform 100ms var(--ease-out);
  }
  .node:active { transform: scale(0.97); }
  .node.active { color: var(--ink); }
  .node-index {
    display: grid; place-items: center;
    width: 1.5rem; height: 1.5rem; flex-shrink: 0;
    border: 1px solid var(--cell-off); border-radius: 50%;
    color: var(--muted-ink); font: 500 0.8125rem/1 var(--sans);
  }
  .node.active .node-index { color: var(--focus-ink); border-color: var(--blue-line); }
  .pipe-grid:not(:has(.px-icon, .node-tag)) .node { flex-direction: row; justify-content: center; }
  @container pipeline (max-width: 30rem) {
    .pipe-wrap .pipe-grid:not(:has(.px-icon, .node-tag)) { grid-template-columns: minmax(0, 1fr); gap: 4px; }
    .pipe-wrap .pipe-grid:not(:has(.px-icon, .node-tag)) .node { justify-content: start; text-align: left; }
  }
  .px-icon { display: block; flex-shrink: 0; shape-rendering: crispEdges; }
  .px-icon.sz-sm { width: 20px; height: 20px; }
  .px-icon.sz-md { width: 36px; height: 36px; }
  .px-icon.sz-lg { width: 48px; height: 48px; }
  .node-name { min-width: 0; font: 520 0.875rem/1.35 var(--sans); overflow-wrap: anywhere; }
  .node-tag { font-size: 0.75rem; letter-spacing: 0.02em; color: var(--ink-secondary); overflow-wrap: anywhere; }
  .node.active .node-tag { color: var(--blue); }
"""),
    ({"PixelCanvas"}, """\
  /* PixelCanvas */
  .pixel-strip-wrap {
    padding-top: 10px;
    border-top: 1px dotted var(--hair);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .pixel-canvas {
    width: 100%;
    height: 36px;
    display: block;
    image-rendering: pixelated;
    image-rendering: crisp-edges;
    touch-action: pan-y;
  }
  .strip-caption {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 6px 12px;
    font-size: 0.75rem;
    letter-spacing: 0.02em;
    color: var(--ink-secondary);
  }
"""),
    ({"Text"}, """\
  /* Typography */
  .txt-title {
    font-family: var(--sans);
    font-size: 0.94rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.25;
    font-optical-sizing: auto;
    color: var(--ink);
    overflow-wrap: anywhere;
  }
  .txt-subtitle { font-size: 0.75rem; letter-spacing: 0.02em; color: var(--blue); overflow-wrap: anywhere; }
  .txt-note {
    font-family: var(--sans);
    font-size: 0.875rem;
    line-height: 1.55;
    color: var(--ink-secondary);
    margin: 0;
    overflow-wrap: anywhere;
  }
  .txt-mono { font-size: 0.75rem; color: var(--ink); overflow-wrap: anywhere; }
  .txt-caption { font-size: 0.75rem; letter-spacing: 0.02em; color: var(--ink-secondary); overflow-wrap: anywhere; }
"""),
    ({"Matrix"}, """\
  /* Matrix (zero-stagger crisp functional bars, subgrid-aligned across all rows) */
  .matrix {
    display: grid;
    grid-template-columns: minmax(0, 1fr) clamp(60px, 24%, 116px) fit-content(30%);
    gap: 8px;
    align-items: center;
    min-width: 0;
  }
  .m-row {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    align-items: center;
    min-width: 0;
  }
  .m-k {
    font: 400 0.84375rem/1.45 var(--sans);
    color: var(--ink-secondary);
    overflow-wrap: anywhere;
  }
  .m-v { font-size: 0.75rem; color: var(--ink); text-align: right; overflow-wrap: anywhere; }
  .m-cells {
    display: grid;
    grid-template-columns: repeat(10, minmax(3px, 1fr));
    gap: 3px;
    align-items: center;
  }
  .cell {
    aspect-ratio: 1;
    width: 100%;
    background: var(--cell-off);
    transition: background-color 120ms var(--ease-out);
  }
  .cell.on { background: var(--blue); }
"""),
    ({"PresetBar", "SegmentedControl"}, """\
  /* PresetBar */
  .preset-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    font-size: 0.75rem;
  }
  .preset-group {
    position: relative;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 14px;
    padding-bottom: 3px;
  }
  .preset-ink {
    position: absolute;
    left: 0;
    bottom: 0;
    width: 1px;
    height: 1.5px;
    background: var(--blue);
    transform-origin: 0 50%;
    pointer-events: none;
    opacity: 0;
    transition: opacity 120ms var(--ease-out);
  }
  .preset-label { font-size: 0.75rem; letter-spacing: 0.02em; color: var(--ink-secondary); }
  .preset-btn {
    position: relative;
    border: 0;
    background: transparent;
    padding: 2px 0;
    font: inherit;
    color: var(--ink-secondary);
    cursor: pointer;
    transition: color 140ms var(--ease-out), transform 100ms var(--ease-out);
  }
  .preset-btn::before { content: ""; position: absolute; inset: -10px 0; }
  .preset-btn:active { transform: scale(0.97); }
  .preset-btn.active { color: var(--blue); }
"""),
    ({"Slider"}, """\
  /* Custom pointer-captured Slider */
  .ctrl { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .ctrl-top { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 2px 8px; font-size: 0.8125rem; }
  .ctrl-name { color: var(--ink-secondary); font-family: var(--sans); overflow-wrap: anywhere; }
  .ctrl-val { color: var(--ink); font-weight: 600; overflow-wrap: anywhere; }
  .trk {
    position: relative;
    height: 22px;
    display: flex;
    align-items: center;
    cursor: pointer;
    touch-action: none;
    border-radius: var(--control-radius);
  }
  .trk::before { content: ""; position: absolute; inset: -11px 0; }
  .trk[data-dragging="true"] { cursor: grabbing; }
  .trk-rail { position: relative; width: 100%; height: 4px; border-radius: 2px; background: var(--cell-off); overflow: hidden; }
  .trk-fill { position: absolute; inset: 0; background: var(--blue); transform-origin: 0 50%; }
  .trk-thumb-wrap {
    position: absolute;
    top: 50%;
    left: 0;
    width: 14px;
    height: 14px;
    margin-top: -7px;
    margin-left: -7px;
    pointer-events: none;
  }
  .trk-thumb {
    position: relative;
    width: 100%;
    height: 100%;
    border-radius: 50%;
    background: var(--blue);
    display: flex;
    align-items: center;
    justify-content: center;
    transition: transform 120ms var(--ease-out);
  }
  .trk[data-dragging="true"] .trk-thumb { transition: none; transform: scale(1.1); }
  .trk-thumb::before {
    content: "";
    position: absolute;
    inset: -3px;
    border-radius: inherit;
    background: var(--blue);
    opacity: 0;
    transform: scale(0.9);
    pointer-events: none;
    transition: opacity 120ms var(--ease-out), transform 120ms var(--ease-out);
  }
  .trk-thumb::after { content: ""; position: relative; z-index: 1; width: 4px; height: 4px; border-radius: 50%; background: #ffffff; opacity: 0.92; }
  .trk[data-dragging="true"] .trk-thumb::before { opacity: 0.22; transform: scale(1); }
"""),
    ({"Plot"}, """\
  /* Plot */
  .plot-wrap { container-type: inline-size; display: grid; grid-template-columns: minmax(0, 1fr); min-width: 0; overflow-wrap: anywhere; }
  .plot-meta, .plot-reading { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; }
  .plot-meta { grid-area: 1/1; color: var(--ink-secondary); font-size: 0.8125rem; justify-content: space-between; margin-bottom: 6px; }
  .plot-meta[hidden], .plot-position[hidden] { display: none; }
  .plot-position { display: grid; min-width: 0; }
  .plot-position::before, .plot-caption { grid-area: 1/1; }
  .plot-position::before { content: attr(data-longest); visibility: hidden; }
  .plot-title { color: var(--ink); font: 500 0.9375rem/1.4 var(--sans); letter-spacing: -0.012em; }
  .plot-reading { grid-area: 2/1; align-self: start; line-height: 1.25; font-variant-numeric: tabular-nums; }
  .plot-reserve { visibility: hidden; pointer-events: none; user-select: none; }
  .plot-value {
    font: 600 clamp(1.875rem, 9.5cqi, 2.25rem)/1.12 var(--sans);
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.045em;
  }
  .plot-unit { font-size: 0.58em; font-weight: 500; letter-spacing: -0.015em; }
  .plot-value.missing { color: var(--ink-secondary); letter-spacing: -0.01em; }
  .plot-value.missing .plot-number { font-size: 1.125rem; }
  .plot-change { color: var(--blue); font-size: 1rem; font-weight: 600; letter-spacing: -0.02em; }
  .plot-reference { color: var(--ink-secondary); font: 0.875rem/1.45 var(--sans); }
  .plot-change:empty, .plot-reference:empty { display: none; }
  .plot-reading.precise .plot-value { font-size: clamp(1.125rem, 6.8cqi, 1.625rem); }
  @container (max-width: 28rem) {
    .plot-reference { flex-basis: 100%; }
    .plot-reading.precise .plot-change { font-size: 0.875rem; }
    .plot-title { flex-basis: 100%; }
  }
  .plot-svg { grid-area: 3/1; width: 100%; height: clamp(190px, 32cqi, 236px); margin-top: 16px; display: block; user-select: none; }
  .plot-svg.flat { height: 102px; }
  .plot-svg.interactive { cursor: ew-resize; touch-action: pan-y pinch-zoom; }
  .plot-svg:focus-visible { outline-offset: -2px; }
  .plot-svg[data-dragging="true"] { cursor: grabbing; }
  .plot-svg text { fill: var(--ink-secondary); font: 12px var(--mono); }
  .plot-svg .plot-tick { fill: var(--blue); font-weight: 600; }
  .plot-rule { stroke: var(--hair); shape-rendering: crispEdges; }
  .plot-line, .plot-dots { fill: none; stroke: var(--ink); stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
  .plot-dots { stroke-width: 4; }
  .plot-origin { fill: var(--plot-paper); stroke: var(--ink); stroke-width: 1.5; }
  .plot-guide { stroke: var(--blue-line); stroke-width: 1; shape-rendering: crispEdges; }
  .plot-base { stroke: var(--dim-ink); stroke-dasharray: 2 4; }
  .plot-distance { stroke: var(--blue); fill: none; shape-rendering: crispEdges; }
  .plot-halo { fill: var(--blue-soft); }
  .plot-mark { fill: var(--blue); stroke: var(--plot-paper); stroke-width: 2; paint-order: stroke; }
  @media (prefers-reduced-transparency: reduce), (prefers-contrast: more) {
    .plot-texture { display: none; }
  }
"""),
    ({"Metric"}, """\
  .kpi-box { min-width: 0; font-family: var(--sans); }
  .kpi-k { font-size: 0.84375rem; color: var(--ink-secondary); overflow-wrap: anywhere; }
  .kpi-v {
    font-size: clamp(1.0625rem, 3.4vw, 1.375rem);
    font-weight: 600;
    letter-spacing: -0.02em;
    line-height: 1.15;
    color: var(--ink);
    margin-top: 3px;
    overflow-wrap: anywhere;
    transition: color 140ms var(--ease-out);
  }
  .kpi-v.accent { color: var(--blue); }
"""),
    ({"FormulaValue"}, """\
  .formula-inline { display: inline-flex; align-items: baseline; gap: 6px; font-size: 0.75rem; color: var(--ink-secondary); }
  .formula-inline strong { color: var(--ink); font-weight: 600; }
"""),
    ({"PixelGrid"}, """\
  .heat-block { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .heat-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 4px 8px;
    font-size: 0.75rem;
    letter-spacing: 0.02em;
    color: var(--ink-secondary);
  }
  .heat-svg { width: 100%; height: auto; display: block; shape-rendering: crispEdges; }
  .heat-cell { fill: var(--cell-off); transition: fill 120ms var(--ease-out), fill-opacity 120ms var(--ease-out); }
  .heat-cell.on { fill: var(--blue); fill-opacity: 1; }
  .heat-cell.peak { fill: var(--ink); fill-opacity: 0.92; }
  .heat-cell.lv1 { fill: var(--dim-ink); }
  .heat-cell.lv2 { fill: var(--muted-ink); }
  .heat-cell.lv3 { fill: var(--blue); }
"""),
    ({"Search"}, """\
  .line-icon {
    width: 18px;
    height: 18px;
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.55;
    stroke-linejoin: round;
    stroke-linecap: round;
    pointer-events: none;
  }
  .search-field {
    display: flex;
    align-items: center;
    gap: 7px;
    padding-inline: 10px 0;
    border-radius: var(--control-radius);
    background: var(--stage-tint);
    color: var(--muted-ink);
    box-shadow: inset 0 0 0 1px var(--hair);
    transition: box-shadow 140ms var(--ease-out);
  }
  .search-field:focus-within { box-shadow: inset 0 0 0 1.5px var(--blue); color: var(--ink); }
  .tbl-filter {
    appearance: none;
    flex: 1;
    width: 100%;
    min-width: 0;
    min-height: 36px;
    background: transparent;
    border: 0;
    color: var(--ink);
    caret-color: var(--blue);
    padding: 5px 8px 5px 0;
    outline: none;
    font: 400 0.84375rem/1.45 var(--sans);
  }
  .tbl-filter::placeholder { opacity: 1; color: var(--muted-ink); }
  .tbl-filter::-webkit-search-cancel-button { display: none; }
  .search-clear {
    width: 36px;
    height: 36px;
    display: grid;
    place-items: center;
    padding: 0;
    border: 0;
    border-radius: var(--control-radius);
    background: transparent;
    color: var(--ink-secondary);
    cursor: pointer;
  }
  .search-clear .line-icon { width: 16px; height: 16px; }
  .empty-search {
    display: grid;
    justify-items: center;
    text-align: center;
    padding: 22px 8px;
    font: 400 0.8125rem/1.5 var(--sans);
    color: var(--muted-ink);
    overflow-wrap: anywhere;
  }
  .empty-search .line-icon { width: 76px; height: 55px; margin-bottom: 12px; color: var(--ink-secondary); }
  .empty-search .line-icon path:first-child { opacity: 0.42; }
  .empty-title { color: var(--ink); font-size: 0.9375rem; font-weight: 550; margin-bottom: 3px; }
  .search-clear[hidden], .empty-search[hidden] { display: none; }
  @media (pointer: coarse) {
    .search-clear { width: 44px; height: 44px; }
  }
  @media (forced-colors: active) {
    .search-field:focus-within { outline: 2px solid Highlight; }
  }
"""),
    ({"List"}, """\
  .reader { container: reader / inline-size; min-width: 0; }
  .reader-grid {
    display: grid;
    grid-template-columns: minmax(0, 29%) minmax(0, 1fr);
    gap: 16px;
    font: 400 0.875rem/1.45 var(--sans);
    overflow-wrap: anywhere;
    align-items: start;
  }
  .reader-grid [hidden] { display: none; }
  .list-index, .list-detail, .list-page, .list-empty { min-width: 0; }
  .list-index { display: flex; flex-direction: column; gap: 12px; }
  .list-index:has(> .list-bar) { gap: 4px; }
  .list-bar { position: relative; display: flex; align-items: center; min-height: 56px; padding: 8px 44px 8px 12px; }
  .list-heading { margin: 0; font: 500 1rem/1.35 var(--sans); color: var(--ink); letter-spacing: -0.01em; }
  .list-bar .search-field { position: absolute; inset-inline: 0; }
  .list-bar:focus-within .list-heading, .list-bar:has(input:not(:placeholder-shown)) .list-heading { visibility: hidden; }
  .list-bar:not(:focus-within):has(:placeholder-shown) .search-field {
    inset-inline-start: auto; width: 44px; height: 44px; justify-content: center;
    background: transparent; padding: 0; box-shadow: none;
  }
  .list-bar:not(:focus-within) :placeholder-shown { position: absolute; inset: 0; width: 100%; opacity: 0; cursor: pointer; }
  .list-bar .search-field:hover { color: var(--ink); }
  .list-bar .search-field > .line-icon { width: 18px; height: 18px; }
  .list-scroll {
    overflow-y: auto;
    max-height: 25rem;
    overscroll-behavior: contain;
    scrollbar-width: thin;
    scrollbar-color: var(--dim-ink) transparent;
  }
  .list-group + .list-group { margin-top: 12px; }
  .list-group-label {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding: 4px 12px 6px;
    font-size: 0.78125rem;
    font-weight: 500;
    color: var(--muted-ink);
  }
  .list-count { color: var(--muted-ink); font-variant-numeric: tabular-nums; }
  .list-row, .list-back {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    border: 0;
    padding: 10px 12px;
    background: transparent;
    border-radius: var(--control-radius);
    color: var(--ink-secondary);
    font: inherit;
    text-align: start;
    overflow-wrap: anywhere;
    cursor: pointer;
    transition: background-color 100ms var(--ease-out), color 100ms var(--ease-out);
  }
  .list-row { width: 100%; color: color-mix(in srgb, var(--ink) 86%, transparent); }
  .list-row + .list-row { margin-top: 3px; }
  .list-row .line-icon { color: var(--muted-ink); width: 20px; height: 20px; }
  .list-copy { display: grid; min-width: 0; gap: 2px; }
  .list-label { font-size: 0.9375rem; font-weight: 450; letter-spacing: -0.012em; }
  .list-summary, .list-source { font-size: 0.8125rem; color: var(--muted-ink); }
  .list-source { margin-bottom: 10px; }
  .list-row[aria-current] { background: var(--picked); color: var(--ink); }
  .list-row[aria-current] .line-icon { color: var(--focus-ink); }
  .list-row:focus-visible, .list-back:focus-visible, .search-clear:focus-visible {
    outline: 2px solid var(--blue);
    outline-offset: -2px;
  }
  .list-page:focus-visible { outline: 2px solid var(--blue); outline-offset: -2px; border-radius: var(--inset-radius); }
  .list-page > .plot-wrap:only-child .plot-title { font: 500 1rem/1.35 var(--sans); letter-spacing: -0.01em; }
  @container reader (width > 37rem) {
    /* A motion figure has a 370px drawing and 84px of header and spacing, plus one hint line. */
    .list-detail:has(> .list-page > :is(.lab-spring, .lab-ease):only-child) { min-height: calc(454px + 1.25rem); }
    .list-page:not([hidden]):has(> .lab:only-child) { display: grid; min-height: 100%; }
    .list-detail:has(> .list-page:not([hidden]) > .lab:only-child) { padding: 0; }
    .list-detail:has(> .list-page > .lab:only-child) .list-page > .plot-wrap:only-child .plot-svg:not(.flat) { height: 284px; }
    .list-page > .plot-wrap:only-child .plot-meta { align-items: center; margin-block: -2px 20px; }
  }
  .list-back { display: none; }
  .list-detail, .list-empty {
    padding: 20px;
    background: var(--panel);
    border-radius: var(--radius, 16px);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 6%, transparent), 0 1px 3px #0002;
    align-self: stretch;
  }
  .list-empty { align-content: center; }
  .list-title {
    margin: 0 0 12px;
    color: var(--ink);
    font: 600 1.25rem/1.3 var(--sans);
    letter-spacing: -0.023em;
  }
  .list-page > .txt-note {
    white-space: pre-wrap;
    font-size: 0.9375rem;
    line-height: 1.6;
    color: color-mix(in srgb, var(--ink) 86%, transparent);
  }
  @media (hover: hover) and (pointer: fine) {
    .list-row:not([aria-current]):hover, .list-back:hover, .search-clear:hover { color: var(--ink); background: var(--hovered); }
  }
  .list-row:active, .list-back:active, .search-clear:active { background: var(--picked); color: var(--ink); }
  @container reader (max-width: 37rem) {
    .reader-grid { grid-template-columns: minmax(0, 1fr); gap: 0; }
    .list-detail, .list-empty { background: transparent; padding: 0; box-shadow: none; }
    .list-page > .plot-wrap:only-child .plot-meta:has(.plot-title) { padding-top: 11px; margin-bottom: 12px; }
    .list-empty { padding-block: 28px; }
    .reader-grid.reading > .list-index, .reader-grid:not(.reading) > .list-detail { display: none; }
    .list-back { display: flex; gap: 3px; padding: 0 10px 0 2px; margin: 0 0 10px; color: var(--ink); }
    .list-back .line-icon { color: var(--ink-secondary); }
    .list-row:not([aria-current]) { color: var(--ink); }
    .list-row::after {
      content: "";
      margin-inline: auto 4px;
      width: 7px;
      height: 7px;
      flex: none;
      border: solid var(--muted-ink);
      border-width: 1.5px 1.5px 0 0;
      transform: rotate(45deg);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .list-row, .list-back, .search-field { transition: none; }
  }
"""),
    ({"Table"}, """\
  /* Table */
  .table-shell { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .table-shell .search-field { width: min(100%, 20rem); }
  .table-wrap { overflow-x: auto; overscroll-behavior-x: contain; }
  .em-table { width: 100%; border-collapse: collapse; font: 400 0.875rem/1.45 var(--sans); font-variant-numeric: tabular-nums; }
  .em-table th {
    font-weight: 500;
    font-size: 0.8125rem;
    color: var(--muted-ink);
    padding: 6px 8px 9px;
    border-bottom: 1px solid var(--hair);
    vertical-align: bottom;
  }
  .tbl-sort { position: relative; border: 0; background: transparent; color: inherit; font: inherit; cursor: pointer; padding: 0 12px 0 0; text-align: inherit; }
  .em-table .r .tbl-sort { padding-inline: 12px 0; }
  .em-table td { padding: 10px 8px; color: var(--ink); vertical-align: top; }
  @media (hover: hover) and (pointer: fine) {
    .em-table tbody tr:not(.total, .hl):hover td:not(.tbl-empty) { background: var(--hovered); }
    .em-table tbody td:first-child { border-radius: var(--inset-radius) 0 0 var(--inset-radius); }
    .em-table tbody td:last-child { border-radius: 0 var(--inset-radius) var(--inset-radius) 0; }
  }
  .em-table th[aria-sort="ascending"], .em-table th[aria-sort="descending"] { color: var(--blue); }
  .em-table th[aria-sort="ascending"] .tbl-sort::after, .em-table th[aria-sort="descending"] .tbl-sort::after {
    content: "";
    position: absolute;
    right: 1px;
    top: calc(50% - 2px);
    width: 6px;
    height: 6px;
    border: solid currentColor;
    border-width: 1px 1px 0 0;
    transform: rotate(-45deg);
  }
  .em-table th[aria-sort="descending"] .tbl-sort::after { transform: translateY(-2px) rotate(135deg); }
  .em-table th.r .tbl-sort::after { left: 1px; right: auto; }
  .em-table tr.hl td { color: var(--blue); background: var(--blue-soft); }
  .em-table tr.total td { padding-top: 8px; border-top: 1px dashed var(--hair); color: var(--blue); }
  .em-table .l { text-align: left; }
  .em-table .r { text-align: right; }
  .em-table td.r { color: var(--ink-secondary); }
  .tbl-empty { color: var(--ink-secondary); text-align: center; padding: 12px 8px; }
"""),
    ({"Diff"}, """\
  .split-grid { display: grid; grid-template-columns: minmax(0, 1fr) 1px minmax(0, 1fr); align-items: stretch; }
  .split-div { background: var(--hair); }
  .split-col { padding: 4px 16px 4px 0; display: flex; flex-direction: column; justify-content: space-between; gap: 12px; min-width: 0; }
  .split-col.right { padding: 4px 0 4px 16px; }
  .split-tag { font-size: 0.75rem; letter-spacing: 0.06em; color: var(--ink-secondary); margin-bottom: 6px; }
  .split-col.right .split-tag { color: var(--blue); }
  .split-lines { display: flex; flex-direction: column; gap: 4px; font-size: 0.75rem; overflow-wrap: anywhere; }
  .split-col .split-lines { color: var(--ink-secondary); }
  .split-col.right .split-lines { color: var(--ink); }
  .split-cap { padding-top: 8px; border-top: 1px dotted var(--hair); font-size: 0.75rem; color: var(--ink-secondary); }
"""),
    ({"Blueprint"}, """\
  .bp-box { container-type: inline-size; width: 100%; }
  .bp-flow { display: flex; flex-direction: column; gap: 26px; padding: 10px 0; }
  .bp-step { position: relative; display: flex; align-items: center; gap: 12px; min-width: 0; }
  .bp-bars { display: flex; align-items: flex-end; gap: 3px; height: 24px; max-width: 100%; }
  .bp-bar { width: 7px; background: var(--blue); }
  .bp-label { font-size: 0.75rem; color: var(--ink); overflow-wrap: anywhere; }
  .bp-step + .bp-step::before, .bp-step + .bp-step::after {
    content: "";
    position: absolute;
    color: var(--ink-secondary);
    top: -20px;
    left: 10px;
    height: 14px;
    border-left: 1px dashed;
  }
  .bp-step + .bp-step::after {
    top: -14px;
    left: 7px;
    width: 7px;
    height: 7px;
    border-left: 0;
    border-top: 1px solid;
    border-right: 1px solid;
    transform: rotate(135deg);
  }
  @container (min-width: 38rem) {
    .bp-flow:not(:has(.bp-step:nth-child(6))) {
      flex-direction: row;
      justify-content: center;
      align-items: center;
      gap: 38px;
      text-align: center;
      & .bp-step { flex-direction: column; gap: 6px; }
      & .bp-step + .bp-step::before { left: -30px; top: 50%; width: 22px; height: 0; border-top: 1px dashed; border-left: 0; }
      & .bp-step + .bp-step::after { left: -15px; top: calc(50% - 3px); transform: rotate(45deg); }
    }
  }
  .bp-formulas { margin-top: 10px; padding-top: 10px; border-top: 1px dotted var(--hair); text-align: center; color: var(--ink-secondary); font-size: 0.75rem; }
"""),
    ({"Flashcard"}, """\
  .flashcard {
    border: 1px solid var(--hair);
    border-radius: var(--control-radius);
    background: var(--stage-tint);
    padding: 12px 14px;
    text-align: left;
    font: inherit;
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 6px;
    width: 100%;
    transition: border-color 140ms var(--ease-out), transform 100ms var(--ease-out);
  }
  .flashcard:active { transform: scale(0.99); }
  .flashcard[aria-expanded="true"] { border-color: var(--blue-line); }
  .fc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px; font-size: 0.75rem; color: var(--ink-secondary); }
  .fc-front { font-family: var(--sans); font-size: 0.84rem; font-weight: 600; color: var(--ink); overflow-wrap: anywhere; }
  .fc-back { font-family: var(--sans); font-size: 0.8rem; color: var(--ink-secondary); padding-top: 6px; border-top: 1px dotted var(--hair); overflow-wrap: anywhere; }
"""),
    (set(), """\
  @media (hover: hover) and (pointer: fine) {
    .seg-btn:hover, .preset-btn:hover { color: var(--ink); }
    .mini-btn:hover, .toggle-btn:hover, .flashcard:hover { color: var(--ink); border-color: var(--blue-line); }
    .node:hover { color: var(--ink); }
  }
  @media (pointer: coarse) {
    input, select, textarea, .tbl-filter { font-size: 16px; }
    .seg-btn, .mini-btn, .toggle-btn, .preset-btn, .tbl-sort, .tbl-filter { min-height: 44px; }
    .mini-btn::before, .toggle-btn::before, .preset-btn::before, .seg-btn::before { inset: 0; }
  }
  @media (max-width: 600px) {
    .iui-grid.cols-2 { grid-template-columns: minmax(0, 1fr); }
    .iui-grid.cols-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .em-table :is(td, th) { padding-inline: 5px; }
    .seg-btn { padding-inline: 7px; }
    .pipe-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .split-grid { grid-template-columns: minmax(0, 1fr); gap: 14px; }
    .split-div { height: 1px; width: 100%; }
    .split-col, .split-col.right { padding: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    .node:active, .seg-btn:active, .mini-btn:active, .toggle-btn:active,
    .preset-btn:active, .flashcard:active, .trk[data-dragging="true"] .trk-thumb { transform: none !important; }
  }
"""),
)

V2_CSS_STANDALONE = """
  html, body { background: #0a0b0a; overscroll-behavior: none; }
  body { max-width: 960px; margin-inline: auto; padding: 16px; }
"""

V2_CSS_EMBED = """
  /* Keep the page transparent. Only a light host needs a dark drawing surface. */
  @media (prefers-color-scheme: light) {
    .iui-root { background: var(--background); padding: 16px; border-radius: var(--radius, 16px); }
  }
"""


def build_v2_css(mode: str, types: set[str]) -> str:
    pieces = [V2_CSS_BASE]
    pieces.extend(css for consumers, css in _WIDGET_STYLES if not consumers or consumers & types)
    if {"List", "Lab"} <= types:
        pieces.append(LIST_LAB_CSS)
    pieces.append(V2_CSS_STANDALONE if mode == "standalone" else V2_CSS_EMBED)
    return "\n".join(pieces)

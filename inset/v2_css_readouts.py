"""Shared numeric controls, formula and observation readouts."""

PLOT_CSS = """\
  .plot-wrap { container-type: inline-size; display: grid; grid-template-columns: minmax(0, 1fr); min-width: 0; font-family: var(--sans); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  .plot-meta, .plot-reading { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; }
  .plot-meta { grid-area: 1/1; color: var(--ink-secondary); font-size: 0.8125rem; justify-content: space-between; margin-bottom: 6px; }
  .plot-meta[hidden], .plot-position[hidden] { display: none; }
  .plot-position { display: grid; min-width: 0; }
  .plot-position::before, .plot-caption { grid-area: 1/1; }
  .plot-position::before { content: attr(data-longest); visibility: hidden; }
  .plot-title { color: var(--ink); font: 500 0.9375rem/1.4 var(--sans); letter-spacing: -0.012em; }
  .plot-reading { grid-area: 2/1; align-self: start; align-items: center; gap: 7px 12px; line-height: 1.25; }
  .plot-nav { margin-inline-start: auto; }
  .plot-comparison { flex-basis: 100%; display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 9px; }
  .plot-comparison:not(:has(> :not(:empty))) { display: none; }
  .plot-reserve { visibility: hidden; pointer-events: none; user-select: none; }
  .plot-value.missing { color: var(--ink-secondary); letter-spacing: -0.01em; }
  .plot-value.missing .plot-number { font-size: 1.125rem; }
  .plot-change { color: var(--focus-ink); font-size: 0.9375rem; font-weight: 500; letter-spacing: -0.014em; }
  .plot-reference { color: var(--ink-secondary); font: 0.875rem/1.45 var(--sans); font-variant-numeric: tabular-nums; }
  .plot-gaps { grid-area: 4/1; margin-top: 8px; color: var(--ink-secondary); font-size: 0.8125rem; }
  .plot-change:empty, .plot-reference:empty { display: none; }
  .plot-reading.precise .plot-value { font-size: clamp(1.125rem, 6.8cqi, 1.625rem); }
  @container (max-width: 22rem) {
    .plot-reading.precise .plot-change { font-size: 0.875rem; }
    .plot-meta > :is(.plot-title, .list-caption) { flex-basis: 100%; }
  }
  .plot-svg { grid-area: 3/1; width: 100%; height: clamp(176px, 33cqi, 222px); margin-top: 20px; display: block; user-select: none; }
  .plot-svg.flat { height: 102px; }
  .plot-svg.interactive { cursor: ew-resize; touch-action: pan-y pinch-zoom; }
  .plot-svg:focus-visible { outline-offset: -2px; }
  .plot-svg[data-dragging="true"] { cursor: grabbing; }
  .plot-svg text { fill: var(--ink-secondary); font: 12px var(--sans); font-variant-numeric: tabular-nums; }
  .plot-svg .plot-tick { fill: var(--focus-ink); font-weight: 550; }
  .plot-svg .plot-gap { paint-order: stroke; stroke: var(--plot-paper); stroke-width: 8; stroke-linejoin: round; }
  .plot-rule { stroke: var(--hair); shape-rendering: crispEdges; }
  .plot-line, .plot-dots { fill: none; stroke: var(--ink); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  .plot-dots { stroke-width: 4.5; }
  .plot-origin { fill: var(--plot-paper); stroke: var(--ink); stroke-width: 1.5; }
  .plot-guide { stroke: var(--blue-line); stroke-width: 1; shape-rendering: crispEdges; }
  .plot-base { stroke: var(--dim-ink); stroke-dasharray: 2 4; opacity: 0.7; }
  .plot-distance { stroke: var(--blue); fill: none; shape-rendering: crispEdges; }
  .plot-halo { fill: var(--blue-soft); }
  .plot-mark { fill: var(--blue); stroke: var(--plot-paper); stroke-width: 2; paint-order: stroke; }
  @media (prefers-reduced-transparency: reduce), (prefers-contrast: more) {
    .plot-texture { display: none; }
  }
"""

SLIDER_CSS = """\
  /* Custom pointer-captured Slider */
  .ctrl { display: flex; flex-direction: column; gap: 7px; min-width: 0; font-family: var(--sans); }
  .ctrl-top { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px 8px; font-size: 0.9375rem; letter-spacing: -0.017em; }
  .ctrl-name { flex: 1 1 4.5rem; color: var(--ink); overflow-wrap: anywhere; }
  .ctrl .stepper { min-width: min(100%, 9rem); }
  .ctrl-val { color: var(--ink); font-weight: 500; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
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
  @media (prefers-reduced-motion: no-preference) {
    .trk.gliding :is(.trk-fill, .trk-thumb-wrap) { transition: transform 200ms var(--glide); }
  }
  .trk-thumb-wrap {
    position: absolute;
    top: 50%;
    left: 0;
    width: var(--thumb);
    height: var(--thumb);
    margin-top: calc(var(--thumb) / -2);
    margin-left: calc(var(--thumb) / -2);
    pointer-events: none;
  }
  .trk-thumb {
    position: relative;
    width: 100%;
    height: 100%;
    border-radius: 50%;
    background: #f3f3f4;
    box-shadow: 0 1px 5px #0006;
    transition: transform 120ms var(--ease-out);
  }
  .trk[data-dragging="true"] .trk-thumb { transform: scale(1.08); }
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
  .trk[data-dragging="true"] .trk-thumb::before { opacity: 0.22; transform: scale(1); }
"""

STEPPER_CSS = """\
  .stepper {
    display: grid;
    grid-template-columns: 44px minmax(0, 1fr) 44px;
    min-width: min(100%, 8rem);
    max-width: 100%;
    align-items: center;
    border-radius: 18px;
    background: var(--hovered);
    box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 7%, transparent);
    font: 500 0.875rem/1.35 var(--sans);
    letter-spacing: normal;
    font-variant-numeric: tabular-nums;
    text-align: center;
  }
  .step-key {
    width: 44px;
    height: 36px;
    border: 0;
    border-radius: inherit;
    padding: 0;
    display: grid;
    place-items: center;
    color: var(--ink-secondary);
    background: none;
    position: relative;
    cursor: pointer;
  }
  .step-key::before { content: ""; position: absolute; inset: -4px 0; }
  .step-key svg {
    display: block; width: 16px; height: 16px;
    fill: none; stroke: currentColor; stroke-width: 1.5;
    stroke-linecap: round; stroke-linejoin: round;
    transition: transform 120ms var(--ease-out);
  }
  .step-key[aria-disabled=true] { color: var(--dim-ink); cursor: default; }
  .step-key[aria-disabled=false]:active { background: var(--picked); color: var(--ink); }
  .step-key[aria-disabled=false]:active svg { transform: scale(0.9); }
  @media (hover: hover) and (pointer: fine) {
    .step-key[aria-disabled=false]:hover { color: var(--ink); }
  }
  @media (prefers-reduced-motion: reduce) {
    .step-key[aria-disabled=false]:active svg { transform: none; transition: none; }
  }
  .step-key:focus-visible { outline: 2px solid var(--blue); outline-offset: -2px; }
"""

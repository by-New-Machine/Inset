"""Dark Blueprint illustrations with container-aware controls and labels."""

LAB_CSS = """\
  .lab {
    --rule: color-mix(in srgb, var(--ink) 22%, transparent);
    --guide: color-mix(in srgb, var(--ink) 41%, transparent);
    --dots: repeating-linear-gradient(to right, var(--rule) 0 7px, transparent 7px 18px);
    width: 100%;
    max-width: 720px;
    align-self: center;
    margin-inline: auto;
    font: 0.8125rem/1.5 var(--mono);
    color: var(--ink);
    font-variant-numeric: tabular-nums;
    container-type: inline-size;
    container-name: drawing;
  }
  .lab-head {
    display: flex;
    gap: 16px;
    align-items: center;
    padding-block: 4px;
    position: relative;
  }
  .lab-head::before, .lab-head::after {
    content: "";
    flex: 1;
    height: 9px;
    background:
      linear-gradient(var(--guide),var(--guide)) 4px center / 1px 9px no-repeat,
      linear-gradient(var(--guide),var(--guide)) left center / 9px 1px no-repeat,
      var(--dots) 22px center / calc(100% - 22px) 1px no-repeat;
  }
  .lab-head::after { transform: scaleX(-1); }
  .lab-title { color: var(--blue); text-transform: uppercase; letter-spacing: 0.09em; text-align: center; overflow-wrap: anywhere; }
  .lab-title::before { content: "[ "; }
  .lab-title::after { content: " ]"; }
  .lab-body { margin: 10px auto 16px; max-width: 620px; }
  .lab-foot {
    display: flex;
    gap: 0 20px;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    color: var(--ink-secondary);
    font-size: 0.75rem;
    background: var(--dots) center top / 100% 1px no-repeat;
    padding-top: 5px;
  }
  .lab-hint { font-family: var(--sans); overflow-wrap: anywhere; }
  .lab-actions { display: flex; flex-wrap: wrap; gap: 0 20px; margin-inline-start: auto; }
  .lab-button {
    background: none;
    border: 0;
    border-radius: var(--inset-radius);
    color: var(--blue);
    padding: 0;
    cursor: pointer;
    min-height: 44px;
    font: 500 0.8125rem/1.5 var(--sans);
    overflow-wrap: anywhere;
  }
  .lab-reset { color: var(--ink-secondary); }
  .lab-undo { display: none; }
  .lab-button:hover { color: var(--ink); }
  .lab-button:focus-visible, .lab-dial:focus-visible { outline: 1px solid var(--blue); outline-offset: -1px; }
  .lab-dial {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--blue);
    min-height: 44px;
    min-width: 44px;
    border-radius: var(--inset-radius);
    touch-action: pan-y pinch-zoom;
    cursor: ew-resize;
    white-space: nowrap;
  }
  .lab-digits { border-bottom: 1px dotted var(--blue-line); }
  .lab-dial.active .lab-digits, .lab-dial:hover .lab-digits { border-bottom-style: solid; border-color: currentColor; }
  .lab-unit { color: var(--ink-secondary); }
  .lab-diagram { display: block; width: 100%; fill: none; stroke-width: 1; user-select: none; -webkit-user-select: none; }
  .lab-diagram text { font-family: var(--sans); fill: var(--ink-secondary); font-size: 0.75rem; stroke: none; }
  .lab-construction { stroke: var(--guide); stroke-dasharray: 2 3; }
  .lab-thin { stroke: var(--guide); }
  .lab-grip { cursor: ew-resize; touch-action: pan-y pinch-zoom; }
  .lab-hit { fill: transparent; pointer-events: all; }
  .lab-point { fill: var(--blue); }
  .lab-ring { stroke: var(--blue-line); fill: var(--blue-soft); }
  .lab-grip:hover .lab-ring, .lab-grip:active .lab-ring { stroke: var(--blue); }
  @container drawing (max-width: 380px) {
    .lab-foot { gap: 0 8px; }
    .lab-actions { gap: 0 12px; }
  }
"""

LIST_LAB_CSS = """\
  .list-page > .lab {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    padding: 6px 20px 18px;
    align-self: stretch;
    grid-template-rows: auto 1fr auto;
  }
  .list-page > .lab .lab-head { display: block; padding-block: 10px; line-height: 1; }
  .list-page > .lab:not(:only-child) { padding: 0; }
  .list-page > .lab .lab-title {
    color: var(--ink);
    font: 500 1rem/1.35 var(--sans);
    text-transform: none;
    letter-spacing: -0.01em;
  }
  .list-page > .lab :is(.lab-head, .lab-title)::before,
  .list-page > .lab :is(.lab-head, .lab-title)::after { content: none; }
  .list-page > .lab .lab-body { grid-column: 1 / -1; width: 100%; margin: 4px auto 12px; }
  .list-page > .lab .lab-foot { display: contents; }
  .list-page > .lab .lab-actions { grid-area: 1 / 2; align-items: center; gap: 6px; justify-content: end; margin-inline-end: -6px; }
  .list-page > .lab .lab-hint { grid-column: 1 / -1; color: var(--muted-ink); text-align: center; font-size: 0.8125rem; }
  .list-page > .lab .lab-button { min-width: 44px; color: var(--ink-secondary); }
  .list-page > .lab .lab-button:hover { color: var(--ink); }
  .list-page > .lab .lab-reset { display: grid; place-items: center; }
  .list-page > .lab .lab-reset-text { display: none; }
  .list-page > .lab .lab-undo {
    display: block; width: 30px; height: 30px; padding: 6px;
    stroke: currentColor; fill: none; stroke-width: 1.55; stroke-linecap: round; stroke-linejoin: round;
    border-radius: 50%;
  }
  .list-page > .lab .lab-reset:is(:hover, :focus-visible) .lab-undo { background: var(--hovered); }
  @container reader (max-width: 37rem) {
    .list-page > .lab { padding: 0 0 12px; }
    .list-page > .lab .lab-actions { margin-inline-end: 0; }
  }
  @container drawing (max-width: 17rem) {
    .list-page > .lab .lab-actions { grid-row: 3; grid-column: 1 / -1; margin: auto; }
    .list-page > .lab .lab-head { grid-column: 1 / -1; text-align: center; }
  }
"""

PLAYBACK_CSS = """\
  .lab-time { cursor: ew-resize; touch-action: pan-y pinch-zoom; min-width: 0; }
  .lab-time:focus-visible { outline: 1px solid var(--blue-line); outline-offset: -1px; }
  .lab-link { stroke: var(--blue); stroke-dasharray: 1.5 3.5; stroke-opacity: 0.78; pointer-events: none; }
  .lab-diagram .lab-stamp { fill: var(--blue); }
  .lab-trace { stroke: var(--blue); stroke-width: 1.6; }
  .lab-wire { stroke: var(--ink-secondary); stroke-width: 1.1; }
"""

EASE_CSS = """\
  .lab-code { width: fit-content; max-width: 100%; margin-inline: auto; }
  .lab-ease .lab-body { max-width: 540px; }
  .lab-declaration { display: flex; flex-wrap: wrap; align-items: center; color: var(--ink-secondary); white-space: pre-wrap; overflow-wrap: anywhere; }
  .lab-pair { display: inline-flex; align-items: center; flex-wrap: wrap; }
  .lab-code .lab-dial { min-width: max(44px, 5ch); }
  .lab-pair .lab-dial { justify-content: flex-end; padding-right: 1px; }
  .lab-fn + .lab-pair { margin-inline-start: -1ch; }
  .lab-bezier { height: 282px; }
  .lab-curve { stroke: var(--ink); stroke-width: 1.6; }
  .lab-bezier .lab-grip { touch-action: none; cursor: grab; }
  .lab-bezier .lab-grip:active { cursor: grabbing; }
  .lab-bezier .lab-grip .lab-point { stroke: var(--blue); stroke-width: 1.5; fill: var(--plot-paper); }
  .lab-bezier .lab-grip:hover .lab-point,
  .lab:is([data-active="x1"],[data-active="y1"]) [data-handle="x1"] .lab-point,
  .lab:is([data-active="x2"],[data-active="y2"]) [data-handle="x2"] .lab-point { fill: var(--blue); }
  .lab-phone { cursor: pointer; touch-action: manipulation; }
  .lab-frame { stroke: var(--guide); }
  .lab-screen { fill: var(--stage-tint); }
  .lab-panel { stroke: var(--hair); }
  .lab-paper { fill: var(--plot-paper); stroke: var(--guide); }
  .lab-speaker { stroke: var(--rule); stroke-width: 4; stroke-linecap: round; }
  .lab-heading { stroke: var(--ink-secondary); stroke-width: 3; }
  .lab-line { stroke: var(--rule); stroke-width: 2; }
  .lab-avatar, .lab-cta { fill: var(--rule); }
  @container drawing (max-width: 420px) {
    .lab-code { font-size: 0.75rem; }
    .lab-bezier { height: 260px; }
    .lab-declaration { justify-content: center; }
    .lab-code .lab-dial { letter-spacing: -0.02em; }
  }
  @container drawing (max-width: 307px) {
    .lab-fn { flex-basis: 100%; text-align: center; }
    .lab-fn + .lab-pair { margin-inline-start: 0; }
  }
"""

SPRING_CSS = """\
  .lab-mechanism { display: grid; align-items: center; min-height: 206px; }
  .lab-engine { height: 206px; grid-area: 1 / 1; }
  .lab-settings { grid-area: 1 / 1; justify-self: start; padding-left: 4%; z-index: 1; }
  .lab-setting { display: flex; align-items: center; gap: 1ch; font-family: var(--sans); }
  .lab-setting-label { width: 10ch; color: var(--ink); }
  .lab-setting .lab-digits { min-width: 3ch; text-align: right; }
  .lab-weight { cursor: grab; touch-action: none; }
  .lab-weight:active { cursor: grabbing; }
  .lab-block { stroke: var(--ink-secondary); fill: var(--plot-paper); }
  .lab-weight:hover .lab-block, .lab[data-active="mass"] .lab-block,
  .lab[data-active="damping"] .lab-piston, .lab[data-active="stiffness"] .lab-coil { stroke: var(--blue); }
  .lab-wave { height: max(164px, 7rem); }
  @container drawing (max-width: 440px) {
    .lab-settings { padding: 0; }
    .lab-setting { gap: 0; font-size: 0.75rem; }
    .lab-setting-label { width: 10.5ch; }
  }
  @container drawing (max-width: 16.5rem) {
    .lab-mechanism { display: block; }
    .lab-engine { height: 196px; }
    .lab-settings { width: fit-content; max-width: 100%; margin-inline: auto; }
    .lab-setting { justify-content: space-between; flex-wrap: wrap; }
    .lab-setting-label { width: auto; }
  }
"""

RADII_CSS = """\
  .lab-nested { height: 268px; max-width: 480px; margin-inline: auto; }
  .lab-rim { fill: color-mix(in srgb, var(--ink) 12%, transparent); stroke: var(--guide); }
  .lab-corners { stroke: var(--focus-ink); stroke-width: 2; stroke-linecap: round; }
  .lab-ray { stroke: var(--guide); stroke-dasharray: 2 3; }
  .lab-nested .lab-inner-label { font-size: min(0.875rem, 5cqi); }
  .lab-nested .lab-point { r: 5px; stroke: var(--background); stroke-width: 2px; fill: var(--focus-ink); }
  .lab-nested .lab-ring { r: 10px; }
  .lab[data-active="outer"] [data-handle="outer"] .lab-ring,
  .lab[data-active="inset"] [data-handle="inset"] .lab-ring { stroke: var(--focus-ink); }
  .lab-equation {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto minmax(0, 1fr);
    max-width: 420px;
    align-items: end;
    margin: 4px auto 0;
    text-align: center;
    font: 540 1.3125rem/1.35 var(--sans);
    letter-spacing: -0.025em;
  }
  .lab-term { display: grid; align-self: stretch; grid-template-rows: 1fr auto; justify-items: center; min-width: 0; }
  .lab-term-name { font-size: 0.8125rem; font-weight: 450; color: var(--muted-ink); letter-spacing: 0; overflow-wrap: anywhere; max-width: 100%; }
  .lab-operator, .lab-result { display: flex; align-items: center; min-height: 44px; }
  .lab-operator { color: var(--muted-ink); font-weight: 400; }
  .lab-term .lab-unit { font-size: 0.9375rem; letter-spacing: 0; color: var(--muted-ink); font-weight: 430; }
  .lab-term .lab-dial, .lab-result { color: var(--ink); align-items: baseline; padding-block: 8px; }
  .lab-term .lab-digits { border: 0; text-decoration: underline dotted var(--guide) 1px; text-underline-offset: 4px; }
  .lab-term .lab-dial:is(.active, :hover, :focus-visible) { color: var(--focus-ink); }
  @container drawing (max-width: 360px) {
    .lab-equation { font-size: 1.125rem; }
    .lab-nested { height: 232px; }
  }
  @container drawing (max-width: 16.5rem) {
    .lab-equation { grid-template-columns: minmax(0, 1fr) 1.5ch auto; align-items: center; }
    .lab-term { display: contents; }
    .lab-term-name { grid-column: 1; text-align: left; }
    .lab-equation :is(.lab-dial, .lab-result) { grid-column: 3; justify-self: end; }
    .lab-operator { grid-column: 2; grid-row: 2; }
    .lab-operator:nth-child(4) { grid-row: 3; }
  }
"""

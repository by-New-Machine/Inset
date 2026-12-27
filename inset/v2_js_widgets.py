"""DOM layout, control, and readout runtime for Intelligent UI v2."""

from __future__ import annotations

JS_WIDGETS_HEAD = """\
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const spec = hydrateNullProto(JSON.parse(document.getElementById("iui-v2-data").textContent || "{}"));
  const rootEl = document.getElementById("iui-root");
  const ru = document.documentElement.lang === "ru";
  const uiText = (russian, english) => ru ? russian : english;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const state = hydrateNullProto(spec.state || {});
  const elements = spec.elements || Object.create(null);
  const derivedOrder = spec.derivedOrder || [];
  const subscribers = [];
  const springTargets = [];
  const sliderSprings = new Map();
  let uiRaf = 0;
  let uiLastTs = 0;

  function computeEnv() {
    const env = Object.create(null);
    for (const k of Object.keys(state)) {
      if (typeof state[k] === "number" && Number.isFinite(state[k])) env[k] = state[k];
    }
    for (const pair of derivedOrder) {
      env[pair[0]] = evalAst(pair[1], env);
    }
    return env;
  }

  function notify() {
    const env = computeEnv();
    for (const fn of subscribers) fn(env);
  }

  function driveSprings() {
    if (!uiRaf) {
      uiLastTs = performance.now();
      uiRaf = requestAnimationFrame(tickSprings);
    }
  }

  function tickSprings(ts) {
    uiRaf = 0;
    const dt = Math.min(0.032, Math.max(0.004, (ts - uiLastTs) / 1000));
    uiLastTs = ts;
    let alive = false;
    let stateChanged = false;
    for (const item of springTargets) {
      if (item.step(dt)) alive = true;
    }
    for (const [key, entry] of sliderSprings.entries()) {
      if (!entry.active) continue;
      const moving = stepSpring(entry.spring, dt, reducedMotion, entry.eps);
      const snapped = snapSlider(entry.spring.val, entry.min, entry.max, entry.step);
      entry.visualVal = entry.spring.val;
      state[key] = snapped;
      stateChanged = true;
      if (moving) alive = true;
      else {
        entry.active = false;
        const finalVal = snapSlider(entry.spring.target, entry.min, entry.max, entry.step);
        entry.visualVal = finalVal;
        state[key] = finalVal;
      }
    }
    if (stateChanged) notify();
    if (alive) uiRaf = requestAnimationFrame(tickSprings);
  }

  function interruptAllSliderSprings(exceptKey = null) {
    for (const [k, entry] of sliderSprings.entries()) {
      if (k === exceptKey) continue;
      entry.active = false;
      const cur = Number(state[k]) || 0;
      entry.visualVal = cur;
      snapSpring(entry.spring, cur);
    }
  }

  function numberParts(val, precision, unit = "", unitForms = null) {
    if (!Number.isFinite(val)) return ["—", ""];
    const p = Number.isInteger(precision) ? Math.max(0, Math.min(6, precision)) : 0;
    let s = p === 0 ? String(Math.round(val)) : val.toFixed(p);
    if (/^-0(?:\\.0+)?$/.test(s)) s = s.slice(1);
    const u = Array.isArray(unitForms) ? (" " + formatPlural(Number(s), unitForms)) : unit;
    return [ru ? s.replace(".", ",").replace(/^-/, "−") : s, u];
  }

  function formatNum(val, precision, unit = "", prefix = "", suffix = "", unitForms = null) {
    if (!Number.isFinite(val)) return "—";
    return prefix + numberParts(val, precision, unit, unitForms).join("") + suffix;
  }

  function makePixelSvg(bitmap, sizeCls, label = "") {
    const svg = document.createElementNS(NS, "svg");
    const h = bitmap.length;
    const w = h ? bitmap[0].length : 12;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.setAttribute("class", "px-icon " + sizeCls);
    if (label) {
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", label);
    } else {
      svg.setAttribute("aria-hidden", "true");
    }
    bitmap.forEach((row, y) => {
      for (let x = 0; x < row.length; x++) {
        const ch = row[x];
        if (ch === ".") continue;
        const r = document.createElementNS(NS, "rect");
        r.setAttribute("x", String(x));
        r.setAttribute("y", String(y));
        r.setAttribute("width", "1");
        r.setAttribute("height", "1");
        r.setAttribute("fill", ch === "a" ? "var(--blue)" : "currentColor");
        svg.appendChild(r);
      }
    });
    return svg;
  }

  function runAction(act) {
    if (!act) return;
    if (act.action === "setState") {
      interruptAllSliderSprings();
      if (typeof act.bind === "string" && !FORBIDDEN_KEYS.has(act.bind)) state[act.bind] = act.value;
      else if (act.path) setPtr(state, act.path, act.value);
      notify();
    } else if (act.action === "toggleState") {
      if (typeof act.bind === "string" && !FORBIDDEN_KEYS.has(act.bind)) state[act.bind] = !state[act.bind];
      else if (act.path) setPtr(state, act.path, !getPtr(state, act.path));
      notify();
    } else if (act.action === "applyPreset" && act.values) {
      interruptAllSliderSprings();
      for (const k of Object.keys(act.values)) {
        if (!FORBIDDEN_KEYS.has(k)) state[k] = act.values[k];
      }
      notify();
    } else if (act.action === "copyText") {
      copyString(String(act.text || ""), () => {});
    }
  }

  function copyString(text, cb) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(cb, () => fallbackCopy(text, cb));
    } else {
      fallbackCopy(text, cb);
    }
  }

  function fallbackCopy(text, cb) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    document.body.removeChild(ta);
    cb();
  }

  function buildViews(p) {
    return p.layout === "list" ? buildList(p) : buildTabs(p);
  }

  function buildElement(eid) {
    const el = elements[eid];
    if (!el) return document.createDocumentFragment();
    const p = el.props || Object.create(null);
    let node;
    switch (el.type) {
      case "Stack": node = buildStack(el, p); break;
      case "Grid": node = buildGrid(el, p); break;
      case "Stage": node = buildStage(el, p); break;
      case "Topbar": node = buildTopbar(p); break;
      case "Tabs": node = buildViews(p); break;
      case "Slider": node = buildSlider(p); break;
      case "SegmentedControl": node = buildSegmented(p); break;
      case "Toggle": node = buildToggle(p); break;
      case "PresetBar": node = buildPresetBar(p); break;
      case "CopyButton": node = buildCopyButton(p); break;
      case "Metric": node = buildMetric(p); break;
      case "FormulaValue": node = buildFormulaValue(p); break;
      case "Badge": node = buildBadge(p); break;
      case "Text": node = buildText(p); break;
      case "Matrix": node = buildMatrix(p); break;
      case "Table": node = buildTable(p); break;
      case "Diff": node = buildDiff(p); break;
      case "Blueprint": node = p.figure ? buildFigure(p) : buildBlueprint(p); break;
      case "Plot": node = buildPlot(p); break;
      case "Flashcard": node = buildFlashcard(p); break;
      case "PixelIcon": node = makePixelSvg(p._bitmap || [], "sz-" + (p.size || "md"), p.label || ""); break;
      case "PixelNodes": node = buildPixelNodes(p); break;
      case "PixelGrid": node = buildPixelGrid(p); break;
      case "PixelCanvas": node = buildPixelCanvas(p); break;
      default: node = document.createElement("div");
    }
    if (node instanceof Element) bindElement(node, el);
    return node;
  }

  function bindElement(node, el) {
    if (el.on?.click) {
      node.addEventListener("click", () => runAction(el.on.click));
    }
    if (el.visible) {
      subscribers.push(() => {
        node.classList.toggle("iui-hidden", !evalVisible(el.visible, state));
      });
    }
  }

  function provenanceText(p) {
    if (p.provenance) return p.provenance;
    if (p.provenanceKind === "estimate") return ru ? "Оценка" : "Estimate";
    if (p.provenanceKind === "sim") return ru ? "Модель" : "Model";
    return "";
  }

  function appendChildren(parent, ids) {
    (ids || []).forEach(cid => parent.appendChild(buildElement(cid)));
  }
"""

JS_WIDGETS = {
    "Stack": """\
  function buildStack(el, p) {
    const div = document.createElement("div");
    const dir = p.direction === "horizontal" ? "dir-horizontal" : "dir-vertical";
    const gap = "gap-" + (p.gap || "md");
    const align = p.align ? " align-" + p.align : "";
    const noWrap = p.wrap === false ? " no-wrap" : "";
    div.className = `iui-stack ${dir} ${gap}${align}${noWrap}`;
    if (p.surface === "panel") div.classList.add("iui-panel");
    appendChildren(div, el.children);
    return div;
  }
""",
    "Grid": """\
  function buildGrid(el, p) {
    const div = document.createElement("div");
    const cols = Math.max(1, Math.min(4, Number(p.columns) || 2));
    div.className = `iui-grid cols-${cols} gap-${p.gap || "md"}`;
    appendChildren(div, el.children);
    return div;
  }
""",
    "Stage": """\
  function buildStage(el, p) {
    const div = document.createElement("div");
    div.className = "stage-canvas";
    ["tl", "tr", "bl", "br"].forEach(c => {
      const sp = document.createElement("span");
      sp.className = "corner " + c;
      sp.setAttribute("aria-hidden", "true");
      div.appendChild(sp);
    });
    if (p.caption) {
      const meta = document.createElement("div");
      meta.className = "stage-meta";
      const sp = document.createElement("span");
      sp.textContent = p.caption;
      meta.appendChild(sp);
      div.appendChild(meta);
    }
    appendChildren(div, el.children);
    return div;
  }
""",
    "Topbar": """\
  function buildTopbar(p) {
    const bar = document.createElement("div");
    bar.className = "topbar";
    const left = document.createElement("div");
    left.className = "topbar-left";
    const br = document.createElement("h2");
    br.className = "bracket";
    br.textContent = p.bracket || "";
    left.appendChild(br);
    const source = provenanceText(p);
    if (source) {
      const b = document.createElement("span");
      b.className = "badge tone-" + (p.provenanceKind || "fact");
      b.textContent = source;
      left.appendChild(b);
    }
    bar.appendChild(left);
    if (p.rightChild) bar.appendChild(buildElement(p.rightChild));
    return bar;
  }
""",
    "Metric": """\
  function buildMetric(p) {
    const box = document.createElement("div");
    box.className = "kpi-box";
    const v = document.createElement("div");
    v.className = "kpi-v" + (p.accent ? " accent" : "");
    if (p.label) {
      const k = document.createElement("div");
      k.className = "kpi-k";
      k.textContent = p.label;
      box.appendChild(k);
    }
    const number = document.createElement("span");
    const unit = document.createElement("span");
    unit.className = "kpi-unit";
    v.append(number, unit);
    box.appendChild(v);
    subscribers.push(env => {
      const value = p._ast !== undefined ? evalAst(p._ast, env) : p.value;
      [number.textContent, unit.textContent] = typeof value === "number"
        ? numberParts(value, p.precision, p.unit || "", p.unitForms)
        : [String(value ?? ""), p.unit || ""];
      if (p._accentAst !== undefined) {
        v.classList.toggle("accent", Boolean(evalAst(p._accentAst, env)));
      }
    });
    return box;
  }
""",
    "FormulaValue": """\
  function buildFormulaValue(p) {
    const wrap = document.createElement("span");
    wrap.className = "formula-inline";
    if (p.label) {
      const lbl = document.createElement("span");
      lbl.textContent = p.label;
      wrap.appendChild(lbl);
    }
    const strong = document.createElement("strong");
    wrap.appendChild(strong);
    subscribers.push(env => {
      strong.textContent = formatNum(evalAst(p._ast, env), p.precision, p.unit || "", p.prefix || "", p.suffix || "", p.unitForms);
    });
    return wrap;
  }
""",
    "Badge": """\
  function buildBadge(p) {
    const sp = document.createElement("span");
    sp.className = "badge tone-" + (p.tone || "neutral");
    sp.textContent = p.text || "";
    return sp;
  }
""",
    "Text": """\
  function buildText(p) {
    const tag = p.variant === "note" ? "p" : "div";
    const el = document.createElement(tag);
    el.className = "txt-" + (p.variant || "note");
    if (p.bind && p.stateMap) {
      subscribers.push(() => {
        const key = String(state[p.bind] ?? "");
        el.textContent = Object.prototype.hasOwnProperty.call(p.stateMap, key) ? p.stateMap[key] : "";
      });
    } else {
      el.textContent = p.text || "";
    }
    return el;
  }
""",
    "Matrix": """\
  function buildMatrix(p) {
    const wrap = document.createElement("div");
    wrap.className = "matrix";
    const slots = (p.rows || []).map(r => {
      const row = document.createElement("div");
      row.className = "m-row";
      const k = document.createElement("span");
      k.className = "m-k";
      k.textContent = r.label || "";
      k.title = r.label || "";
      const cellsWrap = document.createElement("div");
      cellsWrap.className = "m-cells";
      const cells = [];
      for (let i = 0; i < 10; i++) {
        const c = document.createElement("span");
        c.className = "cell";
        cellsWrap.appendChild(c);
        cells.push(c);
      }
      const v = document.createElement("span");
      v.className = "m-v";
      row.appendChild(k);
      row.appendChild(cellsWrap);
      row.appendChild(v);
      wrap.appendChild(row);
      return { def: r, cells, v };
    });
    subscribers.push(env => {
      slots.forEach(s => {
        const raw = s.def._ast !== undefined ? evalAst(s.def._ast, env) : Number(s.def.value || 0);
        const safe = Number.isFinite(raw) ? raw : 0;
        const n = Math.max(0, Math.min(10, Math.round(safe)));
        s.cells.forEach((c, i) => c.classList.toggle("on", i < n));
        s.v.textContent = s.def.text != null ? String(s.def.text) : (Number.isFinite(raw) ? `${n}/10` : "—");
      });
    });
    return wrap;
  }
""",
}

JS_WIDGETS_TAIL = """\
  rootEl.appendChild(buildElement(spec.root));
  notify();
})();
"""

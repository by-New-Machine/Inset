"""Responsive SVG plots for ordered observations and reactive formulas."""

JS_PLOT = """\
  let plotId = 0;
  const plotText = (r, e) => ru ? r : e;
  const plotFrom = plotText("было ", "from ");
  const plotNumber = new Intl.NumberFormat(plotText("ru", "en"), { maximumFractionDigits: 6 });
  // Measure offscreen. Selecting a point must never force a new layout.
  let axisMeasure;
  function plotWidth(s) {
    if (axisMeasure === undefined) {
      axisMeasure = document.createElement("canvas").getContext("2d");
      if (axisMeasure) axisMeasure.font = "550 12px " + getComputedStyle(rootEl).getPropertyValue("--sans");
    }
    return Math.ceil(axisMeasure?.measureText(s).width ?? Array.from(s).length * 8) + 2;
  }
  const plotRatio = (v, lo, hi) => lo === hi ? 0.5 : (v - lo) / (hi - lo);

  function plotFmt(n, suffix = "") {
    if (!Number.isFinite(n)) return plotText("Нет данных", "No data");
    const abs = Math.abs(n);
    const digits = abs >= 1e15 || (abs > 0 && abs < 1e-6)
      ? abs.toExponential(3).replace(".", plotText(",", "."))
      : plotNumber.format(abs);
    return `${n < 0 ? "−" : ""}${digits}${suffix ? `\xa0${suffix}` : ""}`;
  }

  function plotDelta(y, base, isSeries) {
    // Suppress roundoff from formulas like 0.1 * 3 without losing sub-micro measurements.
    const onGrid = v => Math.abs(Math.round(v * FP_SCALE) / FP_SCALE - v) <= Math.abs(v) * Number.EPSILON;
    const diff = Math.round(y * FP_SCALE) - Math.round(base * FP_SCALE);
    return isSeries || (Number.isSafeInteger(diff) && onGrid(y) && onGrid(base)) ? diff / FP_SCALE : y - base;
  }

  function plotEl(parent, cls, tag = "span") {
    const el = document.createElement(tag);
    el.className = cls;
    parent?.appendChild(el);
    return el;
  }

  function plotShape(tag, attrs) {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
    return el;
  }

  function plotShowAt(el, on, transform) {
    el.style.display = on ? "" : "none";
    if (on && transform) el.setAttribute("transform", transform);
  }

  function observationTicks(values) {
    // Work in millionths so adjacent ticks stay distinct even at a large offset.
    const scaled = values.filter(Number.isFinite).map(v => Math.round(v * FP_SCALE));
    const lo = Math.min(...scaled), hi = Math.max(...scaled);
    if (lo === hi) return [lo / FP_SCALE];
    const target = Math.max(1, (hi - lo) / 4);
    const magnitude = 10 ** Math.floor(Math.log10(target));
    const step = magnitude * [1, 2, 5, 10].find(n => n * magnitude >= target);
    const start = Math.floor(lo / step);
    const count = Math.ceil(hi / step) - start + 1;
    return Array.from({ length: count }, (_, i) => (start + i) * step / FP_SCALE);
  }

  function plotOrigin(label) {
    return label && label.length <= 18 ? " · " + label : "";
  }

  function plotConfig(p) {
    const values = p.values;
    const yTicks = values ? observationTicks(values) : [p.yMin, p.yMin / 2 + p.yMax / 2, p.yMax];
    const unit = (p.yUnit || "").trim();
    const original = values ? values.findIndex(Number.isFinite) : -1;
    const first = p.labels?.[original];
    return {
      values, yTicks, unit,
      originLabel: plotOrigin(first),
      interactive: values ? values.length > 1 : Boolean(p.bindX),
      xMin: values ? 0 : p.xMin,
      xMax: values ? values.length - 1 : p.xMax,
      yMin: yTicks[0],
      yMax: yTicks[yTicks.length - 1],
      diffUnit: unit === "%" ? plotText("п. п.", "pp") : unit,
      baseline: values ? { x: original, y: values[original] } : null,
    };
  }

  function plotComparison(x, y, base, cfg) {
    if (!cfg.interactive) return ["", ""];
    if (!Number.isFinite(base.y)) return ["", plotText("Нет исходного значения", "No starting value")];
    const d = Number.isFinite(y) ? plotDelta(y, base.y, cfg.values) : null;
    if (d === 0) {
      return ["", x === base.x ? plotText("Исходное значение", "Starting value") : plotText("Без изменений", "No change")];
    }
    const sign = d > 0 ? "+" : "";
    const diff = Number.isFinite(d) ? sign + plotFmt(d, cfg.diffUnit) : "";
    return [diff, plotFrom + plotFmt(base.y, cfg.unit) + cfg.originLabel];
  }

  function plotKeyNext(key, x, step, shift, xMin, xMax) {
    const jump = step * (shift ? 5 : 1);
    switch (key) {
      case "ArrowLeft":
      case "ArrowDown": return x - jump;
      case "ArrowRight":
      case "ArrowUp": return x + jump;
      case "Home": return xMin;
      case "End": return xMax;
      default: return null;
    }
  }

  function plotBindInput(svg, io) {
    let ptr = null, start = 0, touch = false;
    const on = (type, fn) => svg.addEventListener(type, fn);
    function point(e, apply) {
      const x = io.at(e);
      if (Number.isFinite(x)) apply(x);
    }
    function down(e) {
      if (ptr !== null || e.button !== 0 || !e.isPrimary) return;
      try { svg.setPointerCapture(e.pointerId); } catch { return; }
      ptr = e.pointerId;
      start = e.clientX;
      touch = e.pointerType === "touch";
      svg.dataset.dragging = "true";
      if (!touch) point(e, io.select);
    }
    function move(e) {
      if (io.hover && ptr === null && e.pointerType === "mouse" && !e.buttons) point(e, io.hover);
      if (ptr !== e.pointerId || (touch && Math.abs(e.clientX - start) < 5)) return;
      touch = false;
      point(e, io.select);
    }
    function stop(e) {
      if (e.pointerId !== ptr) return;
      if (e.type === "pointerup" && touch) point(e, io.select);
      ptr = null;
      delete svg.dataset.dragging;
    }
    function key(e) {
      const next = plotKeyNext(e.key, io.current(), io.step(), e.shiftKey, io.xMin, io.xMax);
      if (next === null) return;
      e.preventDefault();
      io.select(next);
    }
    on("pointerdown", down);
    on("pointermove", move);
    if (io.leave) on("pointerleave", io.leave);
    for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) on(ev, stop);
    on("keydown", key);
  }

  // Equal-width sample slots. At a turning point use a horizontal tangent.
  // Else the harmonic mean keeps both control points within the measured interval.
  function seriesPath(values, sx, sy) {
    const ys = values.map(y => y === null ? null : sy(y));
    function slope(i) {
      if (!Number.isFinite(ys[i - 1])) return ys[i + 1] - ys[i];
      if (!Number.isFinite(ys[i + 1])) return ys[i] - ys[i - 1];
      const a = ys[i] - ys[i - 1], b = ys[i + 1] - ys[i];
      return a * b <= 0 ? 0 : 2 * a * b / (a + b);
    }
    const point = (x, y) => [sx(x).toFixed(2), y.toFixed(2)].join(" ");
    const line = [], dots = [];
    ys.forEach((y, i) => {
      if (y === null) return;
      const prev = Number.isFinite(ys[i - 1]);
      const end = point(i, y);
      if (prev) {
        const first = point(i - 2 / 3, ys[i - 1] + slope(i - 1) / 3);
        const last = point(i - 1 / 3, y - slope(i) / 3);
        line.push("C", first, last, end);
      } else {
        line.push("M", end);
      }
      if (ys.length <= 12 || (!prev && !Number.isFinite(ys[i + 1]))) dots.push("M", end, "h0");
    });
    return { line: line.join(" "), dots: dots.join(" ") };
  }

  function showPlotGaps(wrap, values, labels) {
    if (!values?.includes(null)) return;
    const gaps = values.flatMap((v, i) => v === null ? [labels?.[i] ?? String(i + 1)] : []);
    const short = gaps.length <= 3 && gaps.join(", ").length <= 50;
    const note = plotEl(wrap, "plot-gaps", "div");
    note.textContent = short
      ? plotText("Нет данных", "No data") + " · " + gaps.join(", ")
      : plotText("Пропущено замеров", "Missing samples") + " · " + gaps.length + " / " + values.length;
    return { note, index: gaps.length === 1 ? values.indexOf(null) : -1 };
  }

  function plotStepper(title, slot, move) {
    const labels = [
      plotText("Предыдущий замер", "Previous sample"), plotText("Следующий замер", "Next sample"),
    ];
    return stepper(slot, labels.map(label => title ? label + " · " + title : label), move, true);
  }

  function plotCanvas(p, { interactive, xMin, xMax, yMin, yMax }) {
    const svg = plotShape("svg", {
      class: `plot-svg${interactive ? " interactive" : ""}`,
      role: interactive ? "slider" : "img",
      "aria-label": p.title || spec.title || plotText("График", "Plot"),
    });
    svg.classList.toggle("flat", yMin === yMax);
    if (interactive) {
      svg.setAttribute("tabindex", "0");
      svg.setAttribute("aria-valuemin", String(xMin));
      svg.setAttribute("aria-valuemax", String(xMax));
    }
    return svg;
  }

  function plotSurface(p, cfg, move) {
    const { interactive, yTicks } = cfg;
    const el = plotEl;
    const wrap = el(null, "plot-wrap", "div");
    const meta = el(wrap, "plot-meta", "div");
    if (p.title) el(meta, "plot-title").textContent = p.title;
    const positionSlot = el(meta, "plot-position");
    const position = el(positionSlot, "plot-caption");
    if (p.labels) positionSlot.dataset.longest = longestLabel(p.labels);
    const reading = el(wrap, "plot-reading", "div");
    reading.classList.toggle("precise", yTicks.some(y => plotFmt(y).length > 12));
    const current = el(reading, "plot-value");
    const amount = el(current, "plot-number");
    const suffix = el(current, "plot-unit");
    const navigate = cfg.values && interactive ? plotStepper(p.title, positionSlot, move) : null;
    if (navigate) reading.appendChild(navigate.group);
    meta.hidden = !p.title && Boolean(navigate);
    const comparison = el(reading, "plot-comparison");
    const change = el(comparison, "plot-change");
    const reference = el(comparison, "plot-reference");
    const svg = plotCanvas(p, cfg);
    wrap.appendChild(svg);
    const gap = showPlotGaps(wrap, cfg.values, p.labels);
    if (gap) {
      gap.note.id = `plot-gaps-${++plotId}`;
      svg.setAttribute("aria-describedby", gap.note.id);
    }
    return { wrap, position, reading, current, amount, suffix, change, reference, svg, navigate, gap };
  }

  function longestLabel(texts) {
    return texts.reduce((a, b) => a.length >= b.length ? a : b);
  }

  function formulaX(p, env) {
    if (p.bindX && typeof state[p.bindX] === "number") return state[p.bindX];
    if (typeof env[p.xVar] === "number") return env[p.xVar];
    return p.xMin / 2 + p.xMax / 2;
  }

  function buildPlot(p) {
    const cfg = plotConfig(p);
    const { values, interactive, xMin, xMax, yTicks, yMin, yMax, unit, diffUnit } = cfg;
    const samples = p.samples || 48;
    const fmt = plotFmt, shape = plotShape;
    let baseline = cfg.baseline, selected = xMax, displayed = null;
    const { wrap, position, reading, current, amount, suffix, change, reference, svg, navigate, gap } =
      plotSurface(p, cfg, step => select(selected + step));

    // Let CSS wrap a representative readout in the same grid cell. No DOM measurement on drag.
    function reserveReadout() {
      if (!values || !interactive) return;
      const known = values.filter(Number.isFinite);
      const reserve = reading.cloneNode(true);
      reserve.classList.add("plot-reserve");
      reserve.setAttribute("aria-hidden", "true");
      reserve.inert = true;
      reserve.querySelectorAll("button").forEach(button => button.replaceWith(plotEl(null, "step-key")));
      const put = (cls, val) => { reserve.querySelector(`.plot-${cls}`).textContent = val; };
      put("number", longestLabel(known.map(v => fmt(v))));
      put("unit", unit ? `\xa0${unit}` : "");
      put("change", longestLabel(known.map(v => {
        const d = plotDelta(v, baseline.y, true);
        return d ? `${d > 0 ? "+" : ""}${fmt(d, diffUnit)}` : "";
      })));
      put("reference", plotFrom + fmt(baseline.y, unit) + cfg.originLabel);
      if (!p.labels) put("caption", positionText(xMax));
      wrap.appendChild(reserve);
    }
    reserveReadout();

    const padT = 12, padB = 34, tickGap = 8;
    const tickWidth = Math.max(...yTicks.map(y => plotWidth(fmt(y)))) + 12;
    let W = 360, H = 190, padL = 36, padR = 12;
    const xLabels = [];
    const activeLabel = shape("text", { class: "plot-tick" });
    const pLine = shape("path", { class: "plot-line" });
    const pDots = shape("path", { class: "plot-dots" });
    const pOrigin = shape("circle", { class: "plot-origin", r: 3.25 });
    const pGuide = shape("line", { class: "plot-guide", y1: padT - 4 });
    const pBase = shape("path", { class: "plot-base" });
    const pDistance = shape("path", { class: "plot-distance" });
    const pMark = shape("g", {});
    pMark.append(
      shape("circle", { class: "plot-halo", r: 9 }),
      shape("circle", { class: "plot-mark", r: 4 }),
    );

    const sx = x => padL + plotRatio(x, xMin, xMax) * (W - padL - padR);
    const sy = y => H - padB - plotRatio(Math.min(yMax, Math.max(yMin, y)), yMin, yMax) * (H - padT - padB);
    const inRange = (x, y) => x >= xMin && x <= xMax && Number.isFinite(y) && y >= yMin && y <= yMax;
    const tick = x => values ? (p.labels ? p.labels[x] : String(x + 1)) : fmt(x, (p.xUnit || "").trim());

    function axisText(x, y, anchor, text) {
      const node = shape("text", { x, y, "text-anchor": anchor });
      node.textContent = text;
      svg.appendChild(node);
      return node;
    }

    function drawYTicks() {
      const seen = new Set();
      for (const y of yTicks) {
        const text = fmt(y);
        if (seen.has(text)) continue;
        seen.add(text);
        const cy = sy(y);
        svg.appendChild(shape("line", { class: "plot-rule", x1: padL, x2: W - padR, y1: cy, y2: cy }));
        if (plotWidth(text) <= padL - 6) axisText(padL - 10, cy + 4, "end", text);
      }
    }

    function fitCaption(text, limit) {
      if (plotWidth(text) <= limit) return text;
      const chars = Array.from(text);
      let lo = 1, hi = chars.length;
      while (lo < hi) {
        const mid = Math.ceil((lo + hi) / 2);
        if (plotWidth(chars.slice(0, mid).join("") + "…") <= limit) lo = mid;
        else hi = mid - 1;
      }
      return chars.slice(0, lo).join("") + "…";
    }

    function tickBox(x, text) {
      // Two centred labels need one full width between markers. If one is
      // clamped to the edge, reserve its full width plus half of the other.
      const span = W - padL - padR - tickGap;
      const toEdge = W - Math.max(padL, padR) - tickGap;
      const limit = xMin === xMax ? W * 0.9 : Math.min(W * 0.45, span, toEdge / 1.5);
      const caption = fitCaption(text, limit);
      const w = plotWidth(caption);
      const center = Math.max(w / 2, Math.min(W - w / 2, sx(x)));
      return { caption, center, left: center - w / 2, right: center + w / 2 };
    }

    function tickStep(width) {
      const pitch = width / Math.max(1, values.length - 1);
      const fitAll = values.length <= 12 && values.every((_, i) => plotWidth(tick(i)) + tickGap <= pitch);
      const slots = Math.max(2, Math.min(6, Math.floor(width / 100)));
      return fitAll ? 1 : Math.max(1, Math.round(xMax / slots));
    }

    function tickPositions(width) {
      if (!values) return [xMin, xMin / 2 + xMax / 2, xMax];
      // Widen the interval as a whole instead of dropping a single crowded date.
      for (let step = tickStep(width); step <= xMax; step++) {
        const dates = [];
        for (let x = xMax; x >= 0; x -= step) dates.push(x);
        const boxes = dates.map(x => tickBox(x, tick(x)));
        if (boxes.every((box, i) => !i || box.right + tickGap <= boxes[i - 1].left)) return dates.reverse();
      }
      return [xMax];
    }

    function drawXTicks() {
      const width = W - padL - padR;
      const positions = tickPositions(width);
      const last = tickBox(xMax, tick(xMax));
      let right = -Infinity;
      xLabels.length = 0;
      for (const x of positions) {
        const box = tickBox(x, tick(x));
        if (box.left < right + tickGap || (x !== xMax && box.right + tickGap > last.left)) continue;
        box.el = axisText(box.center, H - 8, "middle", box.caption);
        xLabels.push(box);
        right = box.right;
      }
      activeLabel.setAttribute("y", H - 8);
    }

    function drawGap() {
      if (!gap || gap.index <= xMin || gap.index >= xMax) return;
      const message = plotText("Нет данных", "No data");
      const room = sx(gap.index + 1) - sx(gap.index - 1);
      gap.note.hidden = room >= plotWidth(message) + 18;
      if (!gap.note.hidden) return;
      const label = axisText(sx(gap.index), (H - padB + padT) / 2 + 4, "middle", message);
      label.setAttribute("class", "plot-gap");
    }

    function selectTick(x) {
      if (!interactive) return;
      const box = tickBox(x, tick(x));
      activeLabel.textContent = box.caption;
      activeLabel.setAttribute("text-anchor", "middle");
      activeLabel.setAttribute("x", box.center);
      for (const item of xLabels) {
        item.el.style.visibility = item.right + tickGap <= box.left || item.left >= box.right + tickGap ? "" : "hidden";
      }
    }

    function rebuildChrome() {
      svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
      svg.replaceChildren();
      padL = Math.max(28, Math.min(tickWidth, W - Math.min(108, W / 2)));
      padR = Math.max(12, Math.min(32, Math.ceil(plotWidth(tick(xMax)) / 2), W / 8));
      pGuide.setAttribute("y2", H - padB + 5);
      drawYTicks();
      drawXTicks();
      svg.append(pBase, pLine, pDots, pOrigin, pGuide, pDistance, pMark, activeLabel);
      drawGap();
    }

    function updateMarker(x, y) {
      const ax = sx(x).toFixed(2);
      const bx = sx(baseline.x), by = sy(baseline.y), py = sy(y);
      const valid = inRange(x, y);
      const origin = interactive && inRange(baseline.x, baseline.y);
      plotShowAt(pGuide, interactive && x >= xMin && x <= xMax);
      pGuide.setAttribute("x1", ax);
      pGuide.setAttribute("x2", ax);
      plotShowAt(pMark, valid, `translate(${ax},${py.toFixed(2)})`);
      plotShowAt(pOrigin, origin, `translate(${bx},${by})`);
      const measure = valid && origin && Math.abs(by - py) > 4;
      pBase.setAttribute("d", measure ? `M ${bx} ${by} H ${ax}` : "");
      pDistance.setAttribute("d", measure ? `M ${ax} ${by} h-4 h8 h-4 V ${py}` : "");
    }

    function positionText(x) {
      if (values) return p.labels ? p.labels[x] : `${plotText("Замер ", "Sample ")}${x + 1}${plotText(" из ", " of ")}${values.length}`;
      const axis = sliderAxes.get(p.bindX);
      return `${axis?.label || p.xVar} ${tick(x)}`;
    }

    function show(x, y, resized = false) {
      if (values && !resized && displayed === x) return;
      displayed = x;
      if (!baseline) baseline = { x, y };
      const valid = Number.isFinite(y);
      position.textContent = positionText(x);
      navigate?.update(x === xMin, x === xMax);
      amount.textContent = fmt(y);
      suffix.textContent = valid && unit ? `\xa0${unit}` : "";
      current.classList.toggle("missing", !valid);
      [change.textContent, reference.textContent] = plotComparison(x, y, baseline, cfg);
      if (interactive) {
        svg.setAttribute("aria-valuenow", String(x));
        svg.setAttribute("aria-valuetext", [position, current, change, reference].map(node => node.textContent).filter(Boolean).join(", "));
      }
      selectTick(x);
      updateMarker(x, y);
    }

    // The dot field is decorative. Never fill through a missing reading or across zero.
    function texture() {
      if (!values || values.length < 3 || yMin === yMax || yMin < 0 || values.includes(null)) return null;
      const id = `plot-${++plotId}`;
      const defs = shape("defs", {});
      const dots = shape("pattern", { id, width: 4, height: 4, patternUnits: "userSpaceOnUse" });
      dots.appendChild(shape("rect", { width: 1, height: 1, fill: "white" }));
      const mask = shape("mask", { id: `${id}-mask` });
      mask.appendChild(shape("rect", { width: "100%", height: "100%", fill: `url(#${id})` }));
      const fade = shape("linearGradient", { id: `${id}-fade`, x1: 0, x2: 0, y1: 0, y2: 1 });
      fade.append(
        shape("stop", { offset: 0, "stop-color": "var(--ink)", "stop-opacity": 0.16 }),
        shape("stop", { offset: 1, "stop-color": "var(--ink)", "stop-opacity": 0 }),
      );
      defs.append(dots, mask, fade);
      const field = shape("path", { class: "plot-texture", fill: `url(#${id}-fade)`, mask: `url(#${id}-mask)` });
      return { defs, field };
    }

    const textureLayer = texture();
    function drawSeries() {
      const { line, dots } = seriesPath(values, sx, sy);
      pLine.setAttribute("d", line);
      pDots.setAttribute("d", dots);
      if (textureLayer) {
        textureLayer.field.setAttribute("d", `${line} V ${H - padB} H ${padL} Z`);
        svg.prepend(textureLayer.defs, textureLayer.field);
      }
      const active = displayed ?? selected;
      show(active, values[active], true);
    }

    function drawFormula(env) {
      function valueAt(x) {
        const local = Object.assign(Object.create(null), env);
        local[p.xVar] = x;
        for (const pair of derivedOrder) local[pair[0]] = evalAst(pair[1], local);
        return evalAst(p._ast, local);
      }
      let line = "", move = true;
      for (let i = 0; i <= samples; i++) {
        const x = xMin + (i / samples) * (xMax - xMin);
        const y = valueAt(x);
        if (!Number.isFinite(y)) {
          move = true;
          continue;
        }
        line += `${move ? " M " : " L "}${sx(x).toFixed(2)} ${sy(y).toFixed(2)}`;
        move = false;
      }
      pLine.setAttribute("d", line);
      const x = formulaX(p, env);
      show(x, valueAt(x));
    }

    function cursorValue(x) {
      if (!p._cursorSteps || x <= xMin || x >= xMax) return x;
      const step = Math.round((x - xMin) / (xMax - xMin) * p._cursorSteps);
      return step === p._cursorSteps ? xMax : xMin + step / p._cursorSteps * (xMax - xMin);
    }

    function select(x) {
      const bounded = Math.max(xMin, Math.min(xMax, x));
      if (values) {
        selected = Math.round(bounded);
        show(selected, values[selected]);
        return;
      }
      const entry = sliderAxes.get(p.bindX);
      const next = entry ? snapSlider(bounded, entry.min, entry.max, entry.step) : cursorValue(bounded);
      state[p.bindX] = next;
      notify();
    }

    if (interactive) {
      plotBindInput(svg, {
        xMin, xMax, select,
        at: e => {
          const r = svg.getBoundingClientRect();
          if (!r.width || W <= padL + padR) return null;
          const x = (e.clientX - r.left) * W / r.width;
          return xMin + (x - padL) / (W - padL - padR) * (xMax - xMin);
        },
        hover: values && (x => {
          const i = Math.max(0, Math.min(xMax, Math.round(x)));
          show(i, values[i]);
        }),
        leave: values && (() => show(selected, values[selected])),
        current: () => values ? displayed : Number(state[p.bindX]),
        step: () => {
          const entry = sliderAxes.get(p.bindX);
          return values ? 1 : entry ? entry.step : (xMax - xMin) / 20;
        },
      });
    }

    if ("ResizeObserver" in window) {
      new ResizeObserver(entries => {
        const width = Math.round(entries[0].contentRect.width);
        const height = Math.round(entries[0].contentRect.height);
        if (width > 0 && height > 0 && (width !== W || height !== H)) {
          W = width;
          H = height;
          rebuildChrome();
          if (values) drawSeries();
          else drawFormula(computeEnv());
        }
      }).observe(svg);
    }
    rebuildChrome();
    if (values) drawSeries();
    else subscribers.push(drawFormula);
    return wrap;
  }
"""

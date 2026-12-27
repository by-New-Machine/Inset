"""DOM table, diff, blueprint, flashcard, and pixel widgets for Intelligent UI v2."""

from __future__ import annotations

JS_VISUALS = {
    "Table": """\
  function buildTable(p) {
    const shell = document.createElement("div");
    shell.className = "table-shell";
    let filterText = "";
    let sortCol = -1;
    let sortAsc = true;
    if (p.filterable) searchField(shell, uiText("Поиск по таблице", "Filter table rows"), text => {
      filterText = text;
      renderRows(computeEnv());
    });

    const wrap = document.createElement("div");
    wrap.className = "table-wrap";
    const table = document.createElement("table");
    table.className = "em-table";
    const cols = p.columns || [];
    const align = p.align || cols.map((_, i) => (i === 0 ? "left" : "right"));
    const thead = document.createElement("thead");
    const hr = document.createElement("tr");
    const ths = [];
    cols.forEach((c, idx) => {
      const th = document.createElement("th");
      th.className = align[idx] === "right" ? "r" : "l";
      if (p.sortable) {
        th.setAttribute("aria-sort", "none");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "tbl-sort";
        btn.textContent = String(c);
        btn.addEventListener("click", () => {
          if (sortCol === idx) sortAsc = !sortAsc;
          else { sortCol = idx; sortAsc = true; }
          ths.forEach((h, i) => h.setAttribute("aria-sort", i === sortCol ? (sortAsc ? "ascending" : "descending") : "none"));
          renderRows(computeEnv());
        });
        th.appendChild(btn);
      } else {
        th.textContent = String(c);
      }
      ths.push(th);
      hr.appendChild(th);
    });
    thead.appendChild(hr);
    const tbody = document.createElement("tbody");
    table.appendChild(thead);
    table.appendChild(tbody);
    wrap.appendChild(table);
    shell.appendChild(wrap);

    function cellText(cell, env) {
      if (cell && typeof cell === "object" && cell._ast !== undefined) {
        return formatNum(evalAst(cell._ast, env), cell.precision, cell.unit || "");
      }
      return String(cell ?? "");
    }

    const collator = new Intl.Collator(ru ? "ru" : "en");
    const quantity = ru
      ? /^([+−-]?(?:\\d{1,3}(?:[   ]\\d{3})+|\\d+)(?:[.,]\\d+)?)\\s*([\\p{L}%₽€$/]{0,16})$/u
      : /^([+−-]?(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d+)?)\\s*([\\p{L}%₽€$/]{0,16})$/u;

    function quantityParts(key) {
      const parts = key.length <= 64 && quantity.exec(key);
      if (!parts) return null;
      const raw = parts[1].replace("−", "-");
      const number = Number(ru ? raw.replace(/\\s/g, "").replace(",", ".") : raw.replace(/,/g, ""));
      return Number.isFinite(number) ? { number, unit: parts[2] } : null;
    }

    function numericColumn(rows) {
      // Pick one ordering for the whole column, including rows hidden by a filter.
      let unit;
      for (const row of rows) {
        if (row.missing) continue;
        const parts = quantityParts(row.key);
        if (!parts) return false;
        unit ??= parts.unit;
        if (unit !== parts.unit) return false;
        row.number = parts.number;
      }
      return true;
    }

    function sortRows(rows) {
      for (const row of rows) {
        row.key = (row.vals[sortCol] || "").trim();
        row.missing = !row.key || row.key === "—";
      }
      const numeric = numericColumn(rows);
      rows.sort((a, b) => {
        if (a.missing || b.missing) return Number(a.missing) - Number(b.missing);
        const cmp = numeric ? a.number - b.number : collator.compare(a.key, b.key);
        return sortAsc ? cmp : -cmp;
      });
    }

    function appendRow(cells, cls) {
      const tr = document.createElement("tr");
      tr.className = cls;
      cells.forEach((v, i) => {
        const td = document.createElement("td");
        td.className = align[i] === "right" ? "r" : "l";
        td.textContent = String(v);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    }

    function emptyRow() {
      const td = tbody.insertRow().insertCell();
      td.colSpan = Math.max(1, cols.length);
      td.className = "tbl-empty";
      if (filterText) td.appendChild(emptySearch());
      else td.textContent = uiText("Нет данных", "No data");
    }

    function tableRow(r, env) {
      const cells = Array.isArray(r) ? r : r.cells;
      return { cls: r.highlight ? "hl" : "", vals: cells.map(c => cellText(c, env)) };
    }

    function matchesFilter(row) {
      return row.vals.some(v => v.toLowerCase().includes(filterText));
    }

    function renderRows(env) {
      const rows = (p.rows || []).map(row => tableRow(row, env));
      if (sortCol >= 0) sortRows(rows);
      tbody.replaceChildren();
      const visible = filterText ? rows.filter(matchesFilter) : rows;
      visible.forEach(row => appendRow(row.vals, row.cls));
      if (!tbody.rows.length) emptyRow();
      if (Array.isArray(p.total)) appendRow(p.total, "total");
    }

    subscribers.push(renderRows);
    return shell;
  }
""",
    "Diff": """\
  function buildDiff(p) {
    const grid = document.createElement("div");
    grid.className = "split-grid";
    function side(data, right) {
      const col = document.createElement("div");
      col.className = right ? "split-col right" : "split-col";
      const top = document.createElement("div");
      const tag = document.createElement("div");
      tag.className = "split-tag";
      tag.textContent = (data && data.tag) || "";
      const lines = document.createElement("div");
      lines.className = "split-lines";
      ((data && data.lines) || []).forEach(ln => {
        const d = document.createElement("div");
        d.textContent = String(ln);
        lines.appendChild(d);
      });
      top.appendChild(tag);
      top.appendChild(lines);
      col.appendChild(top);
      if (data && data.caption) {
        const cap = document.createElement("div");
        cap.className = "split-cap";
        cap.textContent = data.caption;
        col.appendChild(cap);
      }
      return col;
    }
    const div = document.createElement("div");
    div.className = "split-div";
    grid.appendChild(side(p.before, false));
    grid.appendChild(div);
    grid.appendChild(side(p.after, true));
    return grid;
  }
""",
    "Blueprint": """\
  function buildBlueprint(p) {
    const box = document.createElement("div");
    box.className = "bp-box";
    const flow = document.createElement("div");
    flow.className = "bp-flow";
    (p.steps || []).forEach(st => {
      const step = document.createElement("div");
      step.className = "bp-step";
      if (Array.isArray(st.bars) && st.bars.length) {
        const bars = document.createElement("div");
        bars.className = "bp-bars";
        st.bars.forEach(v => {
          const b = document.createElement("span");
          b.className = "bp-bar";
          const n = Number(v);
          b.style.height = (Number.isFinite(n) ? Math.max(2, Math.min(24, Math.round(n * 2))) : 2) + "px";
          bars.appendChild(b);
        });
        step.appendChild(bars);
      }
      const lbl = document.createElement("div");
      lbl.className = "bp-label";
      lbl.textContent = st.label || "";
      step.appendChild(lbl);
      flow.appendChild(step);
    });
    box.appendChild(flow);
    if (Array.isArray(p.formulas) && p.formulas.length) {
      const fm = document.createElement("div");
      fm.className = "bp-formulas";
      p.formulas.forEach(f => {
        const d = document.createElement("div");
        d.textContent = String(f);
        fm.appendChild(d);
      });
      box.appendChild(fm);
    }
    return box;
  }
""",
    "Flashcard": """\
  function buildFlashcard(p) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "flashcard";
    btn.setAttribute("aria-expanded", "false");
    const head = document.createElement("div");
    head.className = "fc-head";
    const left = document.createElement("span");
    left.textContent = p.badge || (ru ? "Карточка" : "FLASHCARD");
    const hint = document.createElement("span");
    const reveal = uiText("Показать ответ", "Show answer");
    const conceal = uiText("Скрыть ответ", "Hide answer");
    hint.textContent = p.hint || reveal;
    head.appendChild(left);
    head.appendChild(hint);
    const front = document.createElement("div");
    front.className = "fc-front";
    front.textContent = p.front || "";
    const back = document.createElement("div");
    back.className = "fc-back iui-hidden";
    back.textContent = p.back || "";
    btn.append(head, front, back);
    btn.addEventListener("click", () => {
      const open = btn.getAttribute("aria-expanded") !== "true";
      btn.setAttribute("aria-expanded", String(open));
      back.classList.toggle("iui-hidden", !open);
      if (!p.hint) hint.textContent = open ? conceal : reveal;
    });
    return btn;
  }
""",
    "PixelNodes": """\
  function buildPixelNodes(p) {
    const bind = p.bind;
    const nodes = p.nodes || [];
    const wrap = document.createElement("div");
    wrap.className = "pipe-wrap";
    const glider = document.createElement("div");
    glider.className = "pipe-glider";
    glider.setAttribute("aria-hidden", "true");
    const grid = document.createElement("div");
    grid.className = "pipe-grid";
    grid.setAttribute("role", "listbox");
    grid.setAttribute("aria-label", uiText("Этапы", "Steps"));
    wrap.append(glider, grid);

    const highlight = selectionIndicator(grid, glider);
    const btns = nodes.map((n, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "node";
      b.setAttribute("role", "option");
      b.dataset.nodeId = n.id;
      if (n._bitmap) b.appendChild(makePixelSvg(n._bitmap, "sz-md"));
      else {
        const index = document.createElement("span");
        index.className = "node-index";
        index.setAttribute("aria-hidden", "true");
        index.textContent = String(i + 1);
        b.appendChild(index);
      }
      const nm = document.createElement("span");
      nm.className = "node-name";
      nm.textContent = n.label || n.id;
      b.appendChild(nm);
      if (n.tag) {
        const tg = document.createElement("span");
        tg.className = "node-tag";
        tg.textContent = n.tag;
        b.appendChild(tg);
      }
      b.addEventListener("click", e => {
        state[bind] = n.id;
        notify(e.detail !== 0);
      });
      grid.appendChild(b);
      return b;
    });

    grid.addEventListener("keydown", e => {
      const idx = Math.max(0, btns.findIndex(b => b.dataset.nodeId === String(state[bind])));
      const next = choiceIndex(e, idx, btns.length);
      if (next >= 0) {
        e.preventDefault();
        if (idx === next) highlight(btns[next]);
        state[bind] = btns[next].dataset.nodeId;
        notify();
        btns[next].focus();
      }
    });

    let lastActiveId;
    subscribers.push((_, animate) => {
      const curId = String(state[bind]);
      const stop = btns.find(b => b.dataset.nodeId === curId) || btns[0];
      btns.forEach(b => {
        const on = b.dataset.nodeId === curId;
        b.tabIndex = b === stop ? 0 : -1;
        b.classList.toggle("active", on);
        b.setAttribute("aria-selected", String(on));
      });
      if (curId !== lastActiveId) {
        lastActiveId = curId;
        highlight(stop, animate);
      }
    });
    return wrap;
  }
""",
    "PixelGrid": """\
  function gridBitmapClass(value) {
    const lv = Number(value || 0);
    if (lv >= 3) return "heat-cell lv3";
    if (lv === 2) return "heat-cell lv2";
    if (lv === 1) return "heat-cell lv1";
    return "heat-cell";
  }

  function gridCellClass(index, lit, peak, peakStart) {
    if (index >= lit) return "heat-cell";
    return peak && index >= peakStart ? "heat-cell peak" : "heat-cell on";
  }

  function gridReadout(rawPct, pct, peak, p) {
    if (peak && p.peakLabel) return p.peakLabel;
    return Number.isFinite(rawPct) ? `${Math.round(pct)}${p.unit || "%"}` : "—";
  }

  function paintSaturationGrid(rects, readEl, p, env, cols) {
    const total = rects.length;
    const rawPct = p._valueAst !== undefined ? evalAst(p._valueAst, env) : 0;
    const pct = Number.isFinite(rawPct) ? rawPct : 0;
    const peak = p._peakAst !== undefined ? Boolean(evalAst(p._peakAst, env)) : false;
    const lit = Math.max(0, Math.min(total, Math.round((pct / 100) * total)));
    const peakStart = total - cols;
    rects.forEach((rc, i) => rc.setAttribute("class", gridCellClass(i, lit, peak, peakStart)));
    if (readEl) readEl.textContent = gridReadout(rawPct, pct, peak, p);
  }

  function buildPixelGrid(p) {
    const cols = Number(p.cols), rows = Number(p.rows);
    const total = cols * rows;
    const block = document.createElement("div");
    block.className = "heat-block";
    let readEl = null;
    if (p.label || p._valueAst !== undefined) {
      const head = document.createElement("div");
      head.className = "heat-head";
      const l = document.createElement("span");
      l.textContent = p.label || "";
      readEl = document.createElement("span");
      head.append(l, readEl);
      block.appendChild(head);
    }
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "heat-svg");
    svg.setAttribute("viewBox", `0 0 ${cols * 14 - 4} ${rows * 14 - 4}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", p.label || uiText("Сетка", "Pixel grid"));
    const rects = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const rect = document.createElementNS(NS, "rect");
        rect.setAttribute("x", String(c * 14));
        rect.setAttribute("y", String(r * 14));
        rect.setAttribute("width", "10");
        rect.setAttribute("height", "10");
        rect.setAttribute("class", "heat-cell");
        svg.appendChild(rect);
        rects.push(rect);
      }
    }
    block.appendChild(svg);

    if (p.mode === "bitmap" && Array.isArray(p.cells)) {
      const flat = p.cells.flat();
      rects.forEach((rc, i) => rc.setAttribute("class", gridBitmapClass(flat[i])));
    } else {
      subscribers.push(env => paintSaturationGrid(rects, readEl, p, env, cols));
    }
    return block;
  }
""",
    "PixelCanvas": """\
  const PIXEL_PAL = {
    dim: [237, 237, 235, 36], mid: [237, 237, 235, 96],
    blue: [26, 140, 255, 255], blueMid: [26, 140, 255, 165], blueSoft: [26, 140, 255, 78],
  };

  function pixelRect(img, x, y, w, h, rgba) {
    const x0 = Math.max(0, x), x1 = Math.min(img.width, x + w);
    const y0 = Math.max(0, y), y1 = Math.min(img.height, y + h);
    const { data, width } = img;
    for (let py = y0; py < y1; py++) {
      for (let px = x0; px < x1; px++) {
        const o = (py * width + px) * 4;
        data[o] = rgba[0]; data[o + 1] = rgba[1]; data[o + 2] = rgba[2]; data[o + 3] = rgba[3];
      }
    }
  }

  function drawPixelQueue(img, flowPos, focus) {
    const slots = Math.max(8, Math.floor((img.width - 8) / 6));
    const fillCount = Math.max(1, Math.min(slots, Math.round(slots * Math.max(0.1, Math.min(1, focus)))));
    const pulse = Math.floor(flowPos / 4) % slots;
    for (let s = 0; s < slots; s++) {
      const col = s === pulse ? PIXEL_PAL.blue : s < fillCount ? PIXEL_PAL.blueMid : PIXEL_PAL.dim;
      pixelRect(img, 4 + s * 6, 2, 4, img.height - 4, col);
    }
  }

  function memoryCellColor(colIndex, cursor) {
    if (colIndex === cursor) return PIXEL_PAL.blue;
    const hash = ((colIndex * 2654435761) >>> 28) & 3;
    if (hash === 3) return PIXEL_PAL.blueSoft;
    return hash === 2 ? PIXEL_PAL.mid : PIXEL_PAL.dim;
  }

  function drawPixelMemory(img, flowPos) {
    const cols = Math.max(12, Math.floor((img.width - 8) / 4));
    const midY = Math.floor(img.height / 2);
    const cursor = Math.floor(flowPos * 0.6) % cols;
    for (let c = 0; c < cols; c++) {
      const col = memoryCellColor(c, cursor);
      const x = 4 + c * 4;
      pixelRect(img, x, 1, 2, midY - 1, col);
      pixelRect(img, x, midY + 1, 2, img.height - midY - 2, col);
    }
  }

  function drawPacket(img, i, span, flowPos) {
    const raw = Math.floor((i * (span / 8) + flowPos * 1.4) % span);
    const fwd = i % 2 === 0;
    const lane = fwd ? 2 : Math.max(2, img.height - 4);
    const px = fwd ? 4 + raw : img.width - 5 - raw;
    pixelRect(img, px, lane, 1, 2, fwd ? PIXEL_PAL.blue : PIXEL_PAL.mid);
    pixelRect(img, fwd ? px - 2 : px + 1, lane, 2, 2, PIXEL_PAL.blueSoft);
  }

  function drawPixelPackets(img, flowPos) {
    const midY = Math.floor(img.height / 2);
    const span = Math.max(24, img.width - 8);
    for (let x = 4; x < img.width - 4; x += 2) pixelRect(img, x, midY, 1, 1, PIXEL_PAL.dim);
    for (let i = 0; i < 8; i++) drawPacket(img, i, span, flowPos);
  }

  function drawFlowRail(img, focusX, midY) {
    for (let x = 4; x < img.width - 4; x++) {
      if ((x & 3) < 2) pixelRect(img, x, midY, 1, 1, Math.abs(x - focusX) < 14 ? PIXEL_PAL.blueSoft : PIXEL_PAL.dim);
    }
  }

  function drawFlowStop(img, stop, focusX, midY) {
    const cx = Math.round(img.width * Number(stop));
    const col = Math.abs(cx - focusX) < 5 ? PIXEL_PAL.blue : PIXEL_PAL.mid;
    pixelRect(img, cx - 2, midY - 2, 5, 1, col);
    pixelRect(img, cx - 2, midY + 2, 5, 1, col);
    pixelRect(img, cx - 2, midY - 1, 1, 3, col);
    pixelRect(img, cx + 2, midY - 1, 1, 3, col);
  }

  function drawFlowPulse(img, i, span, flowPos, focusX, nearSpan) {
    const even = i % 2 === 0;
    const lane = even ? 2 : Math.max(2, img.height - 3);
    const px = 4 + Math.floor((i * (span / 6) + flowPos * (even ? 1 : 0.78)) % span);
    if (Math.abs(px - focusX) < nearSpan) {
      pixelRect(img, px, lane, 1, 2, PIXEL_PAL.blue);
      pixelRect(img, px - 2, lane, 2, 2, PIXEL_PAL.blueMid);
      pixelRect(img, px - 4, lane, 2, 2, PIXEL_PAL.blueSoft);
      return;
    }
    pixelRect(img, px, lane, 1, 2, PIXEL_PAL.mid);
    pixelRect(img, px - 4, lane, 4, 2, PIXEL_PAL.dim);
  }

  function drawPixelFlow(img, flowPos, focus, stops) {
    const focusX = Math.round(img.width * focus);
    const midY = Math.floor(img.height / 2);
    const span = Math.max(24, img.width - 8);
    const nearSpan = Math.round(img.width * 0.13);
    drawFlowRail(img, focusX, midY);
    stops.forEach(f => drawFlowStop(img, f, focusX, midY));
    for (let i = 0; i < 6; i++) drawFlowPulse(img, i, span, flowPos, focusX, nearSpan);
  }

  const PIXEL_PAINTERS = {
    queue: drawPixelQueue,
    memory: drawPixelMemory,
    packets: drawPixelPackets,
  };

  function nextPixelRate(ast, env, current) {
    if (ast === undefined) return current;
    const rv = evalAst(ast, env);
    return Number.isFinite(rv) ? Math.max(0.2, Math.min(4.0, rv)) : current;
  }

  function pixelFocusValue(p, state) {
    if (!p.focusBind || !p.focusMap) return null;
    const key = String(state[p.focusBind] ?? "");
    return Object.prototype.hasOwnProperty.call(p.focusMap, key) ? Number(p.focusMap[key]) : null;
  }

  function buildPixelCanvas(p) {
    const wrap = document.createElement("div");
    wrap.className = "pixel-strip-wrap";
    const canvas = document.createElement("canvas");
    canvas.className = "pixel-canvas";
    let W = Number(p.width || 216);
    const H = Number(p.height || 12);
    canvas.width = W;
    canvas.height = H;
    canvas.setAttribute("aria-label", p.caption || uiText("Поток данных", "Pixel stream canvas"));
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    let img = ctx.createImageData(W, H);
    wrap.appendChild(canvas);

    let paused = false;
    let updateButton = () => {};
    let visible = true;
    let flowPos = 22;
    let raf = 0;
    let lastTs = null;
    let focus = 0.125, focusTarget = focus;

    const cap = document.createElement("div");
    cap.className = "strip-caption";
    const leftTxt = document.createElement("span");
    leftTxt.textContent = p.caption || "";
    cap.appendChild(leftTxt);

    if (p.showControls !== false) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mini-btn";
      const sPause = document.createElement("span");
      sPause.className = "dual-slot";
      sPause.textContent = uiText("Пауза", "pause");
      const sPlay = document.createElement("span");
      sPlay.className = "dual-slot";
      btn.append(sPause, sPlay);
      updateButton = () => {
        sPlay.textContent = motionPref.matches ? uiText("По шагам", "step") : uiText("Запустить", "play");
        const stopped = paused || motionPref.matches;
        sPause.classList.toggle("off", stopped);
        sPlay.classList.toggle("off", !stopped);
      };
      updateButton();
      btn.addEventListener("click", () => {
        if (motionPref.matches) {
          advance(0.25);
          return;
        }
        paused = !paused;
        updateButton();
        schedule();
      });
      cap.appendChild(btn);
    }
    wrap.appendChild(cap);

    let rateScale = 1.0;
    const preset = p.preset || "flow";
    const painter = Object.prototype.hasOwnProperty.call(PIXEL_PAINTERS, preset) ? PIXEL_PAINTERS[preset] : drawPixelFlow;
    const focusStops = p.focusMap ? Object.values(p.focusMap) : [0.125, 0.375, 0.625, 0.875];

    function draw() {
      img.data.fill(0);
      painter(img, flowPos, focus, focusStops);
      ctx.putImageData(img, 0, 0);
    }

    function advance(dt) {
      flowPos = (flowPos + dt * 18 * rateScale) % 10000;
      focus += (focusTarget - focus) * (1 - Math.exp(-18 * dt));
      draw();
    }
    function step(ts) {
      raf = 0;
      if (running()) {
        // Keep elapsed time across frames. Reset only on pause or when hidden.
        if (lastTs !== null) advance(Math.min(0.1, Math.max(0, ts - lastTs) / 1000));
        lastTs = ts;
      }
      schedule();
    }
    function running() {
      return !paused && visible && !document.hidden && !motionPref.matches;
    }
    function schedule() {
      if (!running()) {
        if (raf) cancelAnimationFrame(raf);
        raf = 0;
        lastTs = null;
        focus = focusTarget;
        draw();
      } else if (!raf) raf = requestAnimationFrame(step);
    }

    if ("ResizeObserver" in window) {
      new ResizeObserver(entries => {
        const rw = Math.round(entries[0].contentRect.width);
        const maxW = Math.max(8, Math.min(340, Math.floor(4096 / H)));
        const nextW = rw > 0 ? Math.max(8, Math.min(maxW, Math.round(rw / 3))) : W;
        if (nextW !== W) {
          W = nextW;
          canvas.width = W;
          ctx.imageSmoothingEnabled = false;
          img = ctx.createImageData(W, H);
          draw();
        }
      }).observe(canvas);
    }
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(entries => {
        visible = entries.some(e => e.isIntersecting);
        schedule();
      }).observe(canvas);
    }
    document.addEventListener("visibilitychange", schedule);
    motionPref.addEventListener("change", () => {
      updateButton();
      schedule();
    });

    subscribers.push(env => {
      rateScale = nextPixelRate(p._rateAst, env, rateScale);
      const nextFocus = pixelFocusValue(p, state);
      if (nextFocus === null) return;
      focusTarget = nextFocus;
      if (!running() || lastTs === null) {
        focus = focusTarget;
        draw();
      }
    });

    draw();
    schedule();
    return wrap;
  }
""",
}

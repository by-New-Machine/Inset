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

    const gx = createSpring(0, 0.30, 1.0);
    const gy = createSpring(0, 0.30, 1.0);
    springTargets.push({
      step(dt) {
        const mx = stepSpring(gx, dt, reducedMotion);
        const my = stepSpring(gy, dt, reducedMotion);
        glider.style.transform = `translate3d(${gx.val.toFixed(2)}px, ${gy.val.toFixed(2)}px, 0)`;
        return mx || my;
      }
    });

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
        syncGlider(e.detail === 0);
        notify();
      });
      grid.appendChild(b);
      return b;
    });

    grid.addEventListener("keydown", e => {
      const idx = Math.max(0, btns.findIndex(b => b.dataset.nodeId === String(state[bind])));
      const next = choiceIndex(e, idx, btns.length);
      if (next >= 0) {
        e.preventDefault();
        state[bind] = btns[next].dataset.nodeId;
        syncGlider(true);
        notify();
        btns[next].focus();
      }
    });

    let lastW = 0, lastH = 0;
    function syncGlider(snap) {
      const activeBtn = btns.find(b => b.dataset.nodeId === String(state[bind])) || btns[0];
      if (!activeBtn || !activeBtn.offsetWidth) return;
      if (activeBtn.offsetWidth !== lastW) { lastW = activeBtn.offsetWidth; glider.style.width = lastW + "px"; }
      if (activeBtn.offsetHeight !== lastH) { lastH = activeBtn.offsetHeight; glider.style.height = lastH + "px"; }
      gx.target = activeBtn.offsetLeft;
      gy.target = activeBtn.offsetTop;
      if (snap || reducedMotion) {
        snapSpring(gx, gx.target);
        snapSpring(gy, gy.target);
        glider.style.transform = `translate3d(${gx.val.toFixed(2)}px, ${gy.val.toFixed(2)}px, 0)`;
      } else {
        driveSprings();
      }
      glider.classList.add("ready");
    }

    let lastActiveId = null;
    if ("ResizeObserver" in window) new ResizeObserver(() => syncGlider(true)).observe(grid);
    subscribers.push(() => {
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
        syncGlider(false);
      }
    });
    requestAnimationFrame(() => syncGlider(true));
    return wrap;
  }
""",
    "PixelGrid": """\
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
      rects.forEach((rc, i) => {
        const lv = Number(flat[i] || 0);
        rc.setAttribute("class", lv >= 3 ? "heat-cell lv3" : lv === 2 ? "heat-cell lv2" : lv === 1 ? "heat-cell lv1" : "heat-cell");
      });
    } else {
      subscribers.push(env => {
        const rawPct = p._valueAst !== undefined ? evalAst(p._valueAst, env) : 0;
        const pct = Number.isFinite(rawPct) ? rawPct : 0;
        const peak = p._peakAst !== undefined ? Boolean(evalAst(p._peakAst, env)) : false;
        const lit = Math.max(0, Math.min(total, Math.round((pct / 100) * total)));
        const peakStart = total - cols;
        rects.forEach((rc, i) => {
          if (i >= lit) rc.setAttribute("class", "heat-cell");
          else if (peak && i >= peakStart) rc.setAttribute("class", "heat-cell peak");
          else rc.setAttribute("class", "heat-cell on");
        });
        if (readEl) {
          readEl.textContent = peak && p.peakLabel ? p.peakLabel : (Number.isFinite(rawPct) ? `${Math.round(pct)}${p.unit || "%"}` : "—");
        }
      });
    }
    return block;
  }
""",
    "PixelCanvas": """\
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

    let paused = reducedMotion;
    let visible = true;
    let flowPos = 22;
    let raf = 0;
    let lastTs = 0;
    const focusSpring = createSpring(0.125, 0.34, 1.0);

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
      sPause.className = "dual-slot" + (paused ? " off" : "");
      sPause.textContent = uiText("Пауза", "pause");
      const sPlay = document.createElement("span");
      sPlay.className = "dual-slot" + (paused ? "" : " off");
      sPlay.textContent = uiText("Запустить", "play");
      btn.append(sPause, sPlay);
      btn.addEventListener("click", () => {
        paused = !paused;
        sPause.classList.toggle("off", paused);
        sPlay.classList.toggle("off", !paused);
        if (!paused && visible && !document.hidden) schedule();
        else draw();
      });
      cap.appendChild(btn);
    }
    wrap.appendChild(cap);

    const pal = {
      dim: [237, 237, 235, 36], mid: [237, 237, 235, 96],
      blue: [26, 140, 255, 255], blueMid: [26, 140, 255, 165], blueSoft: [26, 140, 255, 78],
    };

    function setPx(x, y, rgba) {
      if (x < 0 || x >= W || y < 0 || y >= H) return;
      const o = (y * W + x) * 4;
      img.data[o] = rgba[0]; img.data[o + 1] = rgba[1]; img.data[o + 2] = rgba[2]; img.data[o + 3] = rgba[3];
    }

    let rateScale = 1.0;
    const preset = p.preset || "flow";

    function draw() {
      img.data.fill(0);
      const focusX = Math.round(W * focusSpring.val);
      const midY = Math.floor(H / 2);
      if (preset === "queue") {
        const slots = Math.max(8, Math.floor((W - 8) / 6));
        const fillCount = Math.max(1, Math.min(slots, Math.round(slots * Math.max(0.1, Math.min(1, focusSpring.val)))));
        for (let s = 0; s < slots; s++) {
          const sx0 = 4 + s * 6;
          const active = s < fillCount;
          const pulse = Math.floor(flowPos / 4) % slots === s;
          const col = pulse ? pal.blue : active ? pal.blueMid : pal.dim;
          for (let y = 2; y < H - 2; y++) {
            for (let dx = 0; dx < 4; dx++) setPx(sx0 + dx, y, col);
          }
        }
      } else if (preset === "memory") {
        const cols = Math.max(12, Math.floor((W - 8) / 4));
        const cursor = Math.floor(flowPos * 0.6) % cols;
        for (let c = 0; c < cols; c++) {
          const hash = ((c * 2654435761) >>> 28) & 3;
          const col = c === cursor ? pal.blue : hash === 3 ? pal.blueSoft : hash === 2 ? pal.mid : pal.dim;
          for (let y = 1; y < H - 1; y++) {
            if (y !== midY) setPx(4 + c * 4, y, col), setPx(5 + c * 4, y, col);
          }
        }
      } else if (preset === "packets") {
        const span = Math.max(24, W - 8);
        for (let x = 4; x < W - 4; x += 2) setPx(x, midY, pal.dim);
        for (let i = 0; i < 8; i++) {
          const dir = i % 2 === 0 ? 1 : -1;
          const lane = dir > 0 ? 2 : Math.max(2, H - 4);
          const raw = Math.floor((i * (span / 8) + flowPos * 1.4) % span);
          const px = dir > 0 ? 4 + raw : W - 5 - raw;
          const col = dir > 0 ? pal.blue : pal.mid;
          for (let t = 0; t < 3; t++) {
            setPx(px - dir * t, lane, t === 0 ? col : pal.blueSoft);
            setPx(px - dir * t, lane + 1, t === 0 ? col : pal.blueSoft);
          }
        }
      } else {
        for (let x = 4; x < W - 4; x++) {
          if ((x & 3) < 2) setPx(x, midY, Math.abs(x - focusX) < 14 ? pal.blueSoft : pal.dim);
        }
        const stops = p.focusMap ? Object.values(p.focusMap) : [0.125, 0.375, 0.625, 0.875];
        stops.forEach(f => {
          const cx = Math.round(W * Number(f));
          const col = Math.abs(cx - focusX) < 5 ? pal.blue : pal.mid;
          for (let dy = -2; dy <= 2; dy++) {
            for (let dx = -2; dx <= 2; dx++) {
              if (Math.abs(dx) === 2 || Math.abs(dy) === 2) setPx(cx + dx, midY + dy, col);
            }
          }
        });
        const span = Math.max(24, W - 8);
        for (let i = 0; i < 6; i++) {
          const lane = i % 2 === 0 ? 2 : Math.max(2, H - 3);
          const offset = Math.floor((i * (span / 6) + flowPos * (i % 2 === 0 ? 1 : 0.78)) % span);
          const px = 4 + offset;
          const near = Math.abs(px - focusX) < Math.round(W * 0.13);
          for (let t = 0; t < 5; t++) {
            const col = near ? (t === 0 ? pal.blue : t < 3 ? pal.blueMid : pal.blueSoft) : (t === 0 ? pal.mid : pal.dim);
            setPx(px - t, lane, col);
            setPx(px - t, lane + 1, col);
          }
        }
      }
      ctx.putImageData(img, 0, 0);
    }

    function step(ts) {
      raf = 0;
      if (paused || !visible || document.hidden) return;
      const dt = lastTs ? Math.min(0.05, (ts - lastTs) / 1000) : 0.016;
      lastTs = ts;
      flowPos = (flowPos + dt * 18 * rateScale) % 10000;
      draw();
      schedule();
    }
    function schedule() {
      if (!raf && !paused && visible && !document.hidden) {
        lastTs = 0;
        raf = requestAnimationFrame(step);
      }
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
        if (visible && !paused && !document.hidden) schedule();
      }).observe(canvas);
    }
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && visible && !paused) schedule();
    });

    springTargets.push({
      step(dt) {
        const m = stepSpring(focusSpring, dt, reducedMotion, 0.001);
        if (paused) draw();
        return m;
      }
    });
    subscribers.push(env => {
      if (p._rateAst !== undefined) {
        const rv = evalAst(p._rateAst, env);
        if (Number.isFinite(rv)) rateScale = Math.max(0.2, Math.min(4.0, rv));
      }
      if (p.focusBind && p.focusMap) {
        const key = String(state[p.focusBind] ?? "");
        if (Object.prototype.hasOwnProperty.call(p.focusMap, key)) {
          focusSpring.target = Number(p.focusMap[key]);
          if (reducedMotion) {
            snapSpring(focusSpring, focusSpring.target);
            draw();
          } else {
            driveSprings();
          }
        }
      }
    });

    draw();
    schedule();
    return wrap;
  }
""",
}

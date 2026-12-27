"""Shared drawing surface, numeric gestures and playback for Blueprint figures."""

JS_LAB = """\
  const figureBuilders = Object.create(null);
  const local = (rus, eng) => ru ? rus : eng;
  const bound = (x, min, max) => Math.min(max, Math.max(min, x));

  function labEl(parent, tag, cls, text) {
    const node = document.createElement(tag);
    node.className = cls;
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
  }

  function attrs(node, props) {
    for (const [k, v] of Object.entries(props)) node.setAttribute(k, String(v));
    return node;
  }

  function vector(parent, tag, cls, props = {}) {
    const node = document.createElementNS(NS, tag);
    attrs(node, { class: cls, ...props });
    parent.appendChild(node);
    return node;
  }

  function pathTo(node, d) {
    node.setAttribute("d", d);
  }

  function diagram(parent, cls) {
    return vector(parent, "svg", "lab-diagram " + cls, { "aria-hidden": true, focusable: false });
  }

  function labButton(parent, text, click) {
    const button = labEl(parent, "button", "lab-button", text);
    button.type = "button";
    button.addEventListener("click", click);
    return button;
  }

  function labKey(event, grid, value) {
    if (event.key === "Home") return grid.min;
    if (event.key === "End") return grid.max;
    const direction = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (typeof direction !== "number") return null;
    return value + direction * grid.step * (event.shiftKey ? 5 : 1);
  }

  function labSlider(node, label, grid, read, write) {
    attrs(node, { role: "slider", tabindex: 0, "aria-label": label, "aria-valuemin": grid.min, "aria-valuemax": grid.max });
    node.addEventListener("keydown", e => {
      const next = labKey(e, grid, read());
      if (next === null) return;
      e.preventDefault();
      write(bound(next, grid.min, grid.max));
    });
  }

  // One captured pointer per illustration. A reset also disarms a still-held pointer.
  function labGestures(root) {
    let drag;
    function end(cancelled) {
      if (!drag) return;
      const { node, id, finish } = drag;
      drag = null;
      delete root.dataset.dragging;
      if (node.hasPointerCapture(id)) node.releasePointerCapture(id);
      if (finish) finish(cancelled);
    }
    function bind(node, start, move, finish) {
      node.addEventListener("pointerdown", e => {
        if (drag || !e.isPrimary || e.button !== 0) return;
        try { node.setPointerCapture(e.pointerId); } catch { return; }
        e.stopPropagation();
        root.dataset.dragging = "true";
        drag = { id: e.pointerId, node, x: e.clientX, y: e.clientY, finish, initial: start(e) };
      });
      const owns = e => drag && drag.node === node && e.pointerId === drag.id;
      node.addEventListener("pointermove", e => {
        if (owns(e)) move(drag.initial, e.clientX - drag.x, e.clientY - drag.y);
      });
      const stop = e => { if (owns(e)) end(e.type !== "pointerup"); };
      for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) node.addEventListener(type, stop);
    }
    return { bind, cancel: () => end(true) };
  }

  function dial(lab, parent, key, title, unit = "", code = false) {
    const grid = lab.grids[key];
    const target = labEl(parent, "span", "lab-dial");
    target.dataset.control = key;
    const text = labEl(target, "span", "lab-digits");
    if (unit) labEl(target, "span", "lab-unit", (code ? "" : " ") + unit);
    const read = () => lab.values[key];
    const write = n => lab.update({ [key]: n }, key);
    labSlider(target, title, grid, read, write);
    target.addEventListener("focus", () => lab.focus(key));
    target.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse" && !lab.root.dataset.dragging) lab.focus(key);
    });
    const pixels = bound(180 * grid.step / (grid.max - grid.min), 0.6, 8);
    lab.drag(target, () => { lab.focus(key); return read(); }, (initial, dx) => write(initial + dx * grid.step / pixels));
    const places = grid.step >= 1 ? 0 : -Math.round(Math.log10(grid.step));
    lab.displays.push(() => {
      let value = read().toFixed(places);
      if (!code && ru) value = value.replace(".", ",");
      text.textContent = value;
      attrs(target, { "aria-valuenow": read(), "aria-valuetext": unit ? value + " " + unit : value });
      target.classList.toggle("active", lab.key === key);
    });
    return target;
  }

  function labHandle(svg, lab, key, begin, move, finish) {
    const handle = vector(svg, "g", "lab-grip", { "data-handle": key });
    vector(handle, "circle", "lab-hit", { r: 22 });
    vector(handle, "circle", "lab-ring", { r: 8 });
    vector(handle, "circle", "lab-point", { r: 3.5 });
    lab.drag(handle, begin, move, finish);
    return handle;
  }

  function place(node, x, y) {
    node.setAttribute("transform", "translate(" + x + " " + y + ")");
  }

  function observeDiagram(svg, draw) {
    const resize = () => {
      const width = svg.clientWidth, height = svg.clientHeight;
      if (!width || !height) return;
      attrs(svg, { viewBox: "0 0 " + width + " " + height });
      draw(width, height);
    };
    new ResizeObserver(resize).observe(svg);
    return resize;
  }

  function buildFigure(p) {
    const root = document.createElement("section");
    const title = p.title || local(...p._titles);
    root.className = "lab lab-" + p.figure;
    root.setAttribute("aria-label", title);
    const head = labEl(root, "div", "lab-head");
    labEl(head, "span", "lab-title", title);
    const body = labEl(root, "div", "lab-body");
    const foot = labEl(root, "div", "lab-foot");
    const help = labEl(foot, "span", "lab-hint");
    if (elements[spec.root].props === p) labEl(help, "span", "lab-source", local("Модель · ", "Model · "));
    const hint = labEl(help, "span", "lab-tip");
    const actions = labEl(foot, "div", "lab-actions");
    const gestures = labGestures(root);
    const initial = Object.fromEntries(Object.entries(p._controls).map(([k, g]) => [k, g.value]));
    const lab = {
      root, body, actions, hint, grids: p._controls, values: { ...initial },
      displays: [], drag: gestures.bind, key: "",
      focus(key) {
        if (lab.key !== key) lab.update({}, key);
      },
      update(patch, key = "") {
        for (const [k, v] of Object.entries(patch)) {
          const g = lab.grids[k];
          lab.values[k] = snapSlider(v, g.min, g.max, g.step);
        }
        lab.key = key;
        root.dataset.active = key;
        for (const show of lab.displays) show();
        drawing.render(patch);
      }
    };
    const drawing = figureBuilders[p.figure](lab);
    function reset() {
      gestures.cancel();
      if (drawing.reset) drawing.reset();
      lab.update(initial);
    }
    const resetTitle = local("Сбросить", "Reset");
    const button = labButton(actions, "", reset);
    button.title = resetTitle;
    button.setAttribute("aria-label", resetTitle);
    const icon = vector(button, "svg", "lab-undo", { viewBox: "0 0 20 20", "aria-hidden": true });
    pathTo(vector(icon, "path", ""), "M3 9a7 7 0 1 1 1.15 5M3 4v5h5");
    labEl(button, "span", "lab-reset-text", resetTitle);
    button.classList.add("lab-reset");
    root.addEventListener("keydown", e => {
      if (e.key === "Escape") reset();
    });
    lab.update(initial);
    return root;
  }
"""

JS_PLAYBACK = """\
  function playback(lab, surface, milliseconds, initial, draw) {
    let frame = 0, time = initial;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const replay = labButton(lab.actions, "", play);
    replay.classList.add("lab-play");
    const title = local("Время", "Time");
    const grid = { min: 0, max: 100, step: 1 };
    labSlider(surface, title, grid, () => Math.round(time * 100), n => seek(n / 100));
    function show(t) {
      time = bound(t, 0, 1);
      const value = Math.round(milliseconds() * time) + local(" мс", " ms");
      const detail = draw(time, value);
      attrs(surface, { "aria-valuenow": Math.round(time * 100), "aria-valuetext": value + ", " + detail });
    }
    function stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      delete lab.root.dataset.playing;
      replay.textContent = motion.matches ? local("По шагам", "Step") : local("Повторить", "Replay");
    }
    function seek(t) {
      stop();
      show(t);
    }
    function play() {
      stop();
      if (motion.matches) { show(time >= 1 ? 0 : time + 0.1); return; }
      const start = performance.now();
      lab.root.dataset.playing = "true";
      function tick(now) {
        const t = bound((now - start) / milliseconds(), 0, 1);
        show(t);
        if (t < 1) frame = requestAnimationFrame(tick);
        else stop();
      }
      show(0);
      frame = requestAnimationFrame(tick);
    }
    function bindTime(area, windowAt) {
      lab.drag(area, e => {
        const { left, length } = windowAt();
        const x = e.clientX - area.getBoundingClientRect().left - left;
        seek(x / length);
        return { x, length };
      }, ({ x, length }, dx) => seek((x + dx) / length));
    }
    stop();
    // Freeze the displayed instant before the user grabs a control, even on a long press.
    lab.body.addEventListener("pointerdown", stop, true);
    motion.addEventListener("change", stop);
    document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
    new ResizeObserver(entries => { if (!entries[0].contentRect.width) stop(); }).observe(lab.root);
    return { play, stop, seek, bindTime, refresh: () => show(time), reset: () => seek(initial),
      release() { if (!motion.matches) play(); } };
  }
"""

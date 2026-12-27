"""CSS timing curve with draggable control points and a linked sheet."""

JS_EASE = """\
  function timingCurve({ x1, y1, x2, y2 }, time) {
    if (time <= 0 || time >= 1) return time;
    const cubic = (a, b, u) => 3 * u * (1 - u) * ((1 - u) * a + u * b) + u ** 3;
    // Time is x, not the curve parameter. Bisection also handles a horizontal x derivative.
    let lo = 0, hi = 1;
    for (let i = 0; i < 28; i++) {
      const u = (lo + hi) / 2;
      const x = cubic(x1, x2, u);
      if (x === time) return cubic(y1, y2, u);
      if (x < time) lo = u;
      else hi = u;
    }
    return cubic(y1, y2, (lo + hi) / 2);
  }

  function timingCode(lab) {
    const code = labEl(lab.body, "div", "lab-code");
    const timing = labEl(code, "div", "lab-declaration", "transition: transform ");
    dial(lab, timing, "duration", local("Длительность", "Duration"), "ms", true);
    timing.append(" ");
    const line = labEl(code, "div", "lab-declaration");
    labEl(line, "span", "lab-fn", "cubic-bezier(");
    const targets = {};
    for (const n of [1, 2]) {
      const pair = labEl(line, "span", "lab-pair");
      for (const axis of ["x", "y"]) {
        const name = axis + n;
        const label = local("Точка " + n + ", ", "Point " + n + ", ") + axis;
        targets[name] = dial(lab, pair, name, label, "", true);
        pair.append(name === "y2" ? ");" : ",");
      }
    }
    return targets;
  }

  let sheetSerial = 0;
  function sheetDiagram(svg, play) {
    const phone = vector(svg, "g", "lab-phone");
    phone.addEventListener("pointerdown", e => e.stopPropagation());
    phone.addEventListener("click", play);
    const id = "phone-" + ++sheetSerial;
    const box = { width: 110, height: 220, rx: 15 };
    vector(vector(svg, "clipPath", "", { id }), "rect", "", box);
    vector(phone, "rect", "lab-screen", box);
    vector(phone, "path", "lab-speaker", { d: "M43 10 H67" });
    for (let i = 0; i < 4; i++) {
      const y = 30 + i * 44;
      vector(phone, "rect", "lab-panel", { x: 10, y, width: 90, height: 36, rx: 5 });
      vector(phone, "path", "lab-line", { d: "M20 " + (y + 13) + " h41 m-41 8 h29" });
    }
    const layer = vector(phone, "g", "", { "clip-path": "url(#" + id + ")" });
    const sheet = vector(layer, "g", "lab-sheet");
    vector(sheet, "rect", "lab-paper", { width: 110, height: 220, rx: 13 });
    vector(sheet, "path", "lab-speaker", { d: "M43 8 H67" });
    vector(sheet, "path", "lab-heading", { d: "M12 24 H55" });
    for (let i = 0; i < 3; i++) {
      const y = 43 + i * 24;
      vector(sheet, "circle", "lab-avatar", { cx: 18, cy: y, r: 5 });
      vector(sheet, "path", "lab-line", { d: "M30 " + (y - 3) + " h59 m-59 6 h35" });
    }
    vector(sheet, "rect", "lab-cta", { x: 12, y: 112, width: 86, height: 22, rx: 11 });
    vector(sheet, "path", "lab-heading", { d: "M42 123 H68" });
    vector(phone, "rect", "lab-frame", box);
    return {
      position(x, bottom, scale) {
        phone.setAttribute("transform", "translate(" + x + " " + (bottom - 220 * scale) + ") scale(" + scale + ")");
      },
      move(progress) { place(sheet, 0, 220 - 148 * progress); }
    };
  }

  function curveWindow(w, h) {
    // Fit the whole phone plus a quarter of the rise below it for negative control points.
    const left = 25, phoneScale = Math.min((h - 42) / (220 + 148 / 4), w / 400);
    const rise = 148 * phoneScale, bottom = (h + (220 - 148 / 4) * phoneScale) / 2 - 7;
    const phoneX = w - 110 * phoneScale - 7;
    const length = Math.max(1, phoneX - left - Math.min(w * 0.17, 100));
    return { left, bottom, length, rise, phoneX, phoneScale, height: h };
  }

  function easeHandles(lab, svg, frame, targets) {
    const link = vector(svg, "path", "lab-link");
    function control(n) {
      const x = "x" + n, y = "y" + n;
      return labHandle(svg, lab, x, () => {
        lab.focus(x);
        return { a: lab.values[x], b: lab.values[y] };
      }, ({ a, b }, dx, dy) => {
        const { length, rise } = frame();
        lab.update({ [x]: a + dx / length, [y]: b - dy / rise }, x);
      });
    }
    const first = control(1), second = control(2);
    return function placeHandles(a, b) {
      place(first, ...a);
      place(second, ...b);
      const target = targets[lab.key];
      if (!target) { pathTo(link, ""); return; }
      const top = target.getBoundingClientRect(), box = svg.getBoundingClientRect();
      const knob = lab.key.endsWith("1") ? a : b;
      const source = bound(top.left + top.width / 2 - box.left, 5, box.width - 5);
      pathTo(link, ["M", source, 0, "L", ...knob].join(" "));
    };
  }

  function easePreview(lab, svg, play) {
    const guide = vector(svg, "path", "lab-link");
    const cursor = vector(svg, "circle", "lab-point", { r: 3.5 });
    const label = vector(svg, "text", "lab-stamp", { "text-anchor": "middle" });
    const edge = vector(svg, "path", "lab-trace");
    const phone = sheetDiagram(svg, play);
    return function show(frame, time, stamp) {
      const { left, length, bottom, rise, phoneX, phoneScale } = frame;
      const progress = timingCurve(lab.values, time);
      const x = left + length * time, y = bottom - rise * progress;
      phone.position(phoneX, bottom, phoneScale);
      phone.move(progress);
      pathTo(guide, ["M", x, bottom + 6, "V", y, "H", phoneX - 7].join(" "));
      pathTo(edge, ["M", phoneX - 9, y, "h 7"].join(" "));
      attrs(cursor, { cx: x, cy: y });
      attrs(label, { x: Math.max(32, x), y: Math.min(frame.height - 4, bottom + rise / 4 + 20) });
      label.textContent = stamp;
      return local("панель ", "sheet ") + Math.round(progress * 100) + "%";
    };
  }

  figureBuilders.ease = function ease(lab) {
    lab.hint.textContent = local("Тяни точки или нажми на телефон", "Drag the points or tap the phone");
    const targets = timingCode(lab);
    const surface = labEl(lab.body, "div", "lab-time");
    const svg = diagram(surface, "lab-bezier");
    const grid = vector(svg, "path", "lab-construction");
    const ruler = vector(svg, "path", "lab-thin");
    const levers = vector(svg, "path", "lab-thin");
    const curve = vector(svg, "path", "lab-curve");
    const zero = vector(svg, "text", "lab-caption");
    const one = vector(svg, "text", "lab-caption");
    zero.textContent = "0";
    one.textContent = "1";
    let frame = curveWindow(320, 280);
    const show = easePreview(lab, svg, () => clock.play());
    const handles = easeHandles(lab, svg, () => frame, targets);
    const clock = playback(lab, surface, () => lab.values.duration, 0.35, (t, label) => show(frame, t, label));
    clock.bindTime(surface, () => frame);
    const redraw = observeDiagram(svg, (w, h) => {
      frame = curveWindow(w, h);
      const { left, length, bottom, rise, phoneX } = frame;
      const right = left + length, top = bottom - rise;
      const { x1, y1, x2, y2 } = lab.values;
      const a = [left + length * x1, bottom - rise * y1];
      const b = [left + length * x2, bottom - rise * y2];
      attrs(zero, { x: left - 19, y: bottom + 4 });
      attrs(one, { x: left - 19, y: top + 4 });
      pathTo(grid, ["M", left, bottom, "H", right, "V", top, "H", left, "Z"].join(" "));
      pathTo(levers, ["M", left, bottom, "L", ...a, "M", right, top, "L", ...b].join(" "));
      pathTo(curve, ["M", left, bottom, "C", ...a, ...b, right, top].join(" "));
      const ticks = [];
      for (let i = 0; i <= 30; i++) ticks.push("M", (right + phoneX) / 2, bottom - rise * i / 30, "h", i % 5 ? 4 : 9);
      pathTo(ruler, ticks.join(" "));
      handles(a, b);
      clock.refresh();
    });
    return {
      reset: clock.reset,
      render(patch) {
        if (Object.keys(patch).length) clock.stop();
        redraw();
      }
    };
  };
"""

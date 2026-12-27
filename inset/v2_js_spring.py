"""A damped oscillator with draggable mass, parameters and time."""

JS_SPRING = """\
  // Unit displacement, zero initial velocity. The real-root form avoids cosh overflow.
  function springResponse({ stiffness, mass, damping }) {
    const b = damping / (2 * mass), discriminant = b * b - stiffness / mass;
    if (Math.abs(discriminant) < 1e-8) return t => (1 + b * t) * Math.exp(-b * t);
    const q = Math.sqrt(Math.abs(discriminant));
    if (discriminant < 0) {
      return t => Math.exp(-b * t) * (Math.cos(q * t) + b / q * Math.sin(q * t));
    }
    return t => ((b + q) * Math.exp((q - b) * t) + (q - b) * Math.exp((-b - q) * t)) / (2 * q);
  }

  function springSettings(lab, parent) {
    const rows = labEl(parent, "div", "lab-settings");
    const names = {
      stiffness: [local("Жёсткость", "Stiffness"), local("Н/м", "N/m")],
      damping: [local("Затухание", "Damping"), local("Н·с/м", "N·s/m")],
      mass: [local("Масса", "Mass"), local("кг", "kg")]
    };
    const cells = {};
    for (const [key, [title, unit]] of Object.entries(names)) {
      const row = labEl(rows, "div", "lab-setting");
      labEl(row, "span", "lab-setting-label", title);
      cells[key] = dial(lab, row, key, title, unit);
    }
    return cells;
  }

  function springCoil(x, start, end) {
    const parts = ["M", x, start, "v 6"];
    for (let i = 1; i <= 16; i++) parts.push("L", x + (i % 2 ? 8 : -8), start + 6 + (end - start - 12) * i / 17);
    parts.push("L", x, end - 6, "V", end);
    return parts.join(" ");
  }

  function springMechanism(lab, displace, release) {
    const part = labEl(lab.body, "div", "lab-mechanism");
    const cells = springSettings(lab, part);
    const svg = diagram(part, "lab-engine");
    const guide = vector(svg, "path", "lab-construction");
    const ceiling = vector(svg, "path", "lab-thin");
    const link = vector(svg, "path", "lab-link");
    const coil = vector(svg, "path", "lab-wire lab-coil");
    const piston = vector(svg, "path", "lab-wire lab-piston");
    const weight = vector(svg, "g", "lab-weight", { "data-handle": "mass" });
    vector(weight, "rect", "lab-hit", { x: -34, y: -22, width: 68, height: 44 });
    vector(weight, "rect", "lab-block", { x: -33, y: -18, width: 66, height: 36, rx: 5 });
    vector(weight, "text", "lab-symbol", { y: 4, "text-anchor": "middle" }).textContent = "m";
    const span = 48;
    let x = 0, rest = 0, value = 0, from, moved;
    lab.drag(weight, () => {
      lab.focus("mass");
      moved = false;
      return value;
    }, (base, dx, dy) => {
      if (!moved && Math.abs(dy) < 2) return;
      moved = true;
      displace(bound(base - dy / span, -1, 1));
    }, cancelled => { if (!cancelled && moved) release(); });

    function show(y) {
      value = y;
      const cy = rest - value * span, end = cy - 18;
      const plate = 24 + (end - 24) * 0.6;
      pathTo(coil, springCoil(x - 17, 24, end));
      pathTo(piston, [
        "M", x + 17, 24, "v 7", "m -8 0 h 16",
        "M", x + 9, 31, "V", plate + 5, "M", x + 25, 31, "V", plate + 5,
        "M", x + 11, plate, "h 12 m -6 0 V", end
      ].join(" "));
      place(weight, x, cy);
      if (!from) return;
      const anchors = { stiffness: [x - 26, (24 + end) / 2], damping: [x + 7, plate], mass: [x - 37, cy] };
      pathTo(link, ["M", ...from, "L", ...anchors[lab.key]].join(" "));
    }
    const redraw = observeDiagram(svg, (w, h) => {
      const stacked = getComputedStyle(part).display === "block";
      x = stacked ? w / 2 : w - Math.min(w * 0.22, 126);
      rest = h - 78;
      const lines = ["M", x - 43, 24, "h 86"];
      for (let i = -41; i < 41; i += 6) lines.push("M", x + i, 24, "l 6 -6");
      pathTo(ceiling, lines.join(" "));
      pathTo(guide, ["M", x - 60, rest, "h 120", "M", x + 49, rest - 4, "v 8"].join(" "));
      const cell = cells[lab.key];
      from = null;
      pathTo(link, "");
      if (cell && !stacked) {
        const a = cell.getBoundingClientRect(), b = svg.getBoundingClientRect();
        if (a.right < b.left + x - 50) from = [a.right - b.left + 5, a.top - b.top + a.height / 2];
      }
      show(value);
    });
    return { show, redraw };
  }

  let springSerial = 0;
  function springTrace(parent, ready) {
    const svg = diagram(parent, "lab-wave");
    const id = "wave-" + ++springSerial;
    const mask = vector(vector(svg, "clipPath", "", { id }), "rect", "lab-clip", { x: 0, y: 0, height: "100%" });
    const grid = vector(svg, "path", "lab-construction");
    const path = vector(svg, "path", "lab-thin");
    const active = vector(svg, "path", "lab-trace", { "clip-path": "url(#" + id + ")" });
    const cursor = vector(svg, "path", "lab-link");
    const dot = vector(svg, "circle", "lab-point", { r: 3.5 });
    const labels = Array.from({ length: 5 }, () => vector(svg, "text", "lab-caption"));
    const stamp = vector(svg, "text", "lab-stamp");
    let left = 20, length = 1, center = 0, amp = 0, font = 12;
    function trace(sample) {
      const points = [];
      for (let i = 0; i <= 240; i++) {
        const t = i / 240;
        points.push(i ? "L" : "M", (left + length * t).toFixed(2), (center - sample(t) * amp).toFixed(2));
      }
      const d = points.join(" ");
      pathTo(path, d);
      pathTo(active, d);
    }
    function show(t, y, label) {
      const x = left + t * length, cy = center - amp * y;
      attrs(mask, { width: x });
      pathTo(cursor, ["M", x, font + 8, "V", center + amp + 5].join(" "));
      attrs(dot, { cx: x, cy });
      attrs(stamp, { x: bound(x, 2.4 * font, left + length - font), y: font, "text-anchor": "middle" });
      stamp.textContent = label;
    }
    const redraw = observeDiagram(svg, (w, h) => {
      font = parseFloat(getComputedStyle(stamp).fontSize);
      left = Math.ceil(1.65 * font);
      length = Math.max(1, w - 2 * left - 2);
      center = h / 2 - 3;
      amp = center - font - 11;
      const guides = ["M", left, center, "h", length];
      labels.forEach((label, i) => {
        const x = left + i / 4 * length;
        label.style.display = i % 2 && length / 4 < 3.5 * font ? "none" : "";
        attrs(label, { x, y: h - Math.ceil(font / 3), "text-anchor": "middle" });
        label.textContent = (i * 0.4).toFixed(1).replace(".", local(",", ".")) + local(" с", " s");
        guides.push("M", x, center + amp, "v 4");
      });
      pathTo(grid, guides.join(" "));
      ready();
    });
    return { trace, show, redraw, windowAt: () => ({ left, length }) };
  }

  figureBuilders.spring = function spring(lab) {
    lab.hint.textContent = local("Потяни груз, число или точку на графике", "Drag the mass, a number, or the graph");
    let amplitude = -1, response = springResponse(lab.values);
    const sample = t => amplitude * response(1.6 * t);
    const model = springMechanism(lab, move, () => clock.release());
    const surface = labEl(lab.body, "div", "lab-time");
    const graph = springTrace(surface, refresh);
    const clock = playback(lab, surface, () => 1600, 0.19, (t, label) => {
      const y = sample(t);
      graph.show(t, y, label);
      model.show(y);
      return local("смещение ", "displacement ") + formatNum(y, 3);
    });
    clock.bindTime(surface, graph.windowAt);
    function refresh() {
      graph.trace(sample);
      clock.refresh();
    }
    function move(y) {
      amplitude = y;
      graph.trace(sample);
      clock.seek(0);
    }
    return {
      reset() {
        amplitude = -1;
        clock.reset();
      },
      render(patch) {
        model.redraw();
        if (!Object.keys(patch).length) return;
        clock.stop();
        response = springResponse(lab.values);
        refresh();
      }
    };
  };
"""

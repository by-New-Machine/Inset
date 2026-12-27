"""Magnified section of two concentric corners, with a clamped inner radius."""

JS_RADII = """\
  function radiiEquation(lab) {
    const eq = labEl(lab.body, "div", "lab-equation");
    function term(title, key) {
      const cell = labEl(eq, "div", "lab-term");
      labEl(cell, "span", "lab-term-name", title);
      if (key) return dial(lab, cell, key, title, "px");
      const result = labEl(cell, "output", "lab-result");
      const number = labEl(result, "span", "lab-number");
      labEl(result, "span", "lab-unit", " px");
      return number;
    }
    term(local("Внешний", "Outer"), "outer");
    labEl(eq, "span", "lab-operator", "−");
    term(local("Отступ", "Inset"), "inset");
    const op = labEl(eq, "span", "lab-operator", "=");
    const result = term(local("Внутренний", "Inner"));
    return function update(diff) {
      op.textContent = diff < 0 ? "<" : "=";
      result.textContent = String(Math.max(0, diff));
      lab.hint.textContent = diff < 0
        ? local("Минимальный радиус — 0 px", "The minimum radius is 0 px")
        : local("Потяни за синюю точку или число", "Drag a blue point or a number");
    };
  }

  let cornerSerial = 0;
  function featherEdge(parent, defs, vertical) {
    // Native SVG masks also fade stroked paths in WebKit.
    const id = "iui-edge-" + ++cornerSerial;
    const shade = vector(defs, "linearGradient", "", { id, x2: vertical ? 0 : 1, y2: vertical ? 1 : 0 });
    vector(shade, "stop", "", { offset: vertical ? 0.62 : 0.45, "stop-color": "white" });
    vector(shade, "stop", "", { offset: 0.98, "stop-color": "white", "stop-opacity": 0 });
    const mask = vector(defs, "mask", "", { id: id + "-mask", maskContentUnits: "objectBoundingBox" });
    vector(mask, "rect", "", { width: 1, height: 1, fill: "url(#" + id + ")" });
    return vector(parent, "g", "", { mask: "url(#" + id + "-mask)" });
  }

  function cornerPaths(svg) {
    const defs = vector(svg, "defs", "");
    const fade = featherEdge(featherEdge(svg, defs, false), defs, true);
    const outer = vector(fade, "path", "lab-rim");
    const arc = vector(svg, "path", "lab-corners");
    const guides = vector(svg, "path", "lab-construction");
    const center = vector(svg, "path", "lab-thin");
    const measure = vector(svg, "path", "lab-ray");
    const label = vector(svg, "text", "lab-inner-label");
    return function paint(w, h, x, y, r, d, radius) {
      // The band has constant thickness. Past the centre, the cutout is square.
      const ox = x + r, oy = y + r, ix = x + d, iy = y + d;
      const a = Math.max(0, r - d), cx = ix + a, cy = iy + a;
      const outside = ["M", w, y, "H", ox, "A", r, r, 0, 0, 0, x, oy, "V", h];
      const inside = a ? ["A", a, a, 0, 0, 1, cx, iy] : [];
      pathTo(outer, [...outside, "H", ix, "V", cy, ...inside, "H", w, "Z"].join(" "));
      pathTo(arc, ["M", ix, cy + 8, "v -8", ...inside, "h 8"].join(" "));
      pathTo(guides, ["M", x, oy, "H", ox, "V", y].join(" "));
      pathTo(center, a ? ["M", cx - 4, cy, "h 8", "M", cx, cy - 4, "v 8"].join(" ") : "");
      const reach = a * Math.SQRT1_2;
      pathTo(measure, ["M", cx, cy, "l", -reach, -reach].join(" "));
      attrs(label, { x: cx + 14, y: cy + 5 });
      label.textContent = "R " + radius + " px";
    };
  }

  figureBuilders.radii = function radii(lab) {
    const svg = diagram(lab.body, "lab-nested");
    const draw = cornerPaths(svg);
    const output = radiiEquation(lab);
    let scale = 1;
    function control(key) {
      return labHandle(svg, lab, key, () => {
        lab.focus(key);
        return lab.values[key];
      }, (base, dx) => lab.update({ [key]: base + dx / scale }, key));
    }
    const corner = control("outer"), inset = control("inset");
    const paint = observeDiagram(svg, (w, h) => {
      // Keep magnification fixed across the full range so the handle tracks the pointer.
      scale = Math.max(0.5, Math.min((h - 72) / lab.grids.outer.max, (w - 44) / 50));
      const left = Math.max(22, Math.min(w * 0.23, (w - scale * 36) / 2)), top = 28;
      const r = scale * lab.values.outer, d = scale * lab.values.inset;
      draw(w, h, left, top, r, d, Math.max(0, lab.values.outer - lab.values.inset));
      place(corner, left + r, top);
      place(inset, left + d, Math.max(top + r + 4, h - 68));
    });
    return { render() {
      output(lab.values.outer - lab.values.inset);
      paint();
    } };
  };
"""

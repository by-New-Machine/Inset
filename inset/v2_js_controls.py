"""Interactive control widgets for Intelligent UI v2 (Tabs, Slider, Segmented, Toggle, PresetBar, CopyButton)."""

from __future__ import annotations

JS_CONTROLS = {
    "Feedback": """\
  // Only transient visuals are cancellable. The selected value is already final.
  function visualFeedback() {
    let effect;
    function stop() {
      effect?.cancel();
      effect = null;
    }
    function play(node, frames, duration, curve = "--ease-out") {
      stop();
      if (motionPref.matches || !node.animate) return;
      const easing = getComputedStyle(node).getPropertyValue(curve).trim();
      effect = node.animate(frames, { duration, easing });
    }
    motionPref.addEventListener("change", stop);
    return { play, stop };
  }
""",
    "Indicator": """\
  function selectionIndicator(host, mark) {
    const ink = mark.classList.contains("preset-ink");
    const feedback = visualFeedback();
    let current;

    function interpolate(before, x, y, end) {
      const after = mark.getBoundingClientRect();
      const dx = before.left - after.left, dy = before.top - after.top;
      if (!dx && !dy && before.width === after.width && before.height === after.height) return;
      const from = `translate3d(${x + dx}px, ${y + dy}px, 0) scale(${before.width / after.width}, ${before.height / after.height})`;
      feedback.play(mark, [{ transform: from }, { transform: end }], 210, "--glide");
    }

    function position(btn, animate = false) {
      const wasVisible = current && mark.classList.contains("ready");
      current = btn;
      const width = btn?.offsetWidth;
      if (!width) {
        feedback.stop();
        mark.classList.remove("ready");
        return;
      }
      // Measure the in-flight box before cancelling. The endpoint stays correct
      // on wrap, scroll and resize. Only the transform changes between frames.
      const before = wasVisible && animate && !motionPref.matches && mark.getBoundingClientRect();
      feedback.stop();
      const x = btn.offsetLeft;
      const y = btn.offsetTop + (ink ? btn.offsetHeight + 1.5 : 0);
      mark.style.width = width + "px";
      if (!ink) mark.style.height = btn.offsetHeight + "px";
      const end = `translate3d(${x}px, ${y}px, 0)`;
      mark.style.transform = end;
      mark.classList.add("ready");
      if (before?.width) interpolate(before, x, y, end);
    }
    if ("ResizeObserver" in window) new ResizeObserver(() => position(current)).observe(host);
    else requestAnimationFrame(() => position(current));
    return position;
  }
""",
    "Stepper": """\
  function stepper(slot, labels, move, arrows = false) {
    const group = document.createElement("span");
    group.className = "stepper" + (arrows ? " plot-nav" : "");
    const keys = labels.map((label, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "step-key";
      b.setAttribute("aria-label", label);
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "0 0 16 16");
      svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS(NS, "path");
      const paths = arrows ? ["M10 3.5 5.5 8l4.5 4.5", "M6 3.5 10.5 8 6 12.5"] : ["M3 8h10", "M3 8h10M8 3v10"];
      path.setAttribute("d", paths[i]);
      svg.appendChild(path);
      b.appendChild(svg);
      b.addEventListener("click", e => {
        if (b.getAttribute("aria-disabled") !== "true") move(i === 0 ? -1 : 1, e.detail !== 0);
      });
      return b;
    });
    group.append(keys[0], slot, keys[1]);
    return {
      group,
      update(atStart, atEnd) {
        keys[0].setAttribute("aria-disabled", String(atStart));
        keys[1].setAttribute("aria-disabled", String(atEnd));
      },
    };
  }
""",
    "ChoiceKeys": """\
  function choiceIndex(e, index, length, vertical = true) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return -1;
    if (!vertical && (e.key === "ArrowUp" || e.key === "ArrowDown")) return -1;
    switch (e.key) {
      case "Home": return 0;
      case "End": return length - 1;
      case "ArrowUp":
      case "ArrowLeft": return (index + length - 1) % length;
      case "ArrowDown":
      case "ArrowRight": return (index + 1) % length;
      default: return -1;
    }
  }
""",
    "Tabs": """\
  let tabSerial = 0;
  function tabListTitle() {
    if (spec.title && spec.title !== "EXPLAIN") return spec.title;
    return ru ? "Разделы" : "Sections";
  }

  function buildTabs(p) {
    const wrap = document.createElement("div");
    wrap.className = "iui-stack dir-vertical gap-md";
    const tabs = p.tabs;
    const bind = p.bind;
    const hasHeader = Object.values(elements).some(el => el.type === "Topbar");
    const fallbackTitle = hasHeader || spec.title === "EXPLAIN" ? "" : spec.title;
    const topbar = document.createElement("div");
    topbar.className = "tabs-heading";
    const left = document.createElement("div");
    left.className = "topbar-left";
    const bracketEl = document.createElement("h2");
    bracketEl.className = "bracket";
    const provEl = document.createElement("span");
    provEl.className = "badge";
    left.appendChild(bracketEl);
    left.appendChild(provEl);
    topbar.appendChild(left);

    const seg = document.createElement("div");
    seg.className = "seg";
    seg.setAttribute("role", "tablist");
    seg.setAttribute("aria-label", tabListTitle());
    const pill = document.createElement("span");
    pill.className = "seg-pill";
    pill.setAttribute("aria-hidden", "true");
    seg.appendChild(pill);

    const highlight = selectionIndicator(seg, pill);
    const btns = [];
    const panels = [];
    const panelHost = document.createElement("div");
    panelHost.className = "iui-stack dir-vertical gap-md";

    function titleFor(cur) {
      const heading = String(cur.bracket || "").trim();
      const child = elements[cur.child];
      const repeated = heading.toLowerCase() === String(cur.label || cur.id).trim().toLowerCase();
      if (heading && !repeated) return heading;
      if (child.props?.figure || child.props?.title || child.type === "Topbar") return "";
      return fallbackTitle;
    }

    function tabHeading(cur) {
      const title = titleFor(cur);
      bracketEl.textContent = title;
      const source = provenanceText(cur);
      left.classList.toggle("iui-hidden", !title && !source);
      if (source) {
        provEl.textContent = source;
        provEl.className = "badge tone-" + (cur.provenanceKind || "fact");
        provEl.classList.remove("iui-hidden");
      } else {
        provEl.classList.add("iui-hidden");
      }
    }

    function applyTabView(tabId, animate) {
      const cur = tabs.find(t => t.id === tabId) || tabs[0];
      if (!cur) return;
      btns.forEach(b => {
        const active = b.dataset.tabId === cur.id;
        b.setAttribute("aria-selected", String(active));
        b.tabIndex = active ? 0 : -1;
      });
      panels.forEach(pn => pn.classList.toggle("iui-hidden", pn.dataset.tabPanel !== cur.id));
      tabHeading(cur);
      highlight(btns.find(b => b.dataset.tabId === cur.id), animate);
    }

    function selectTab(tabId, animate) {
      if (bind) state[bind] = tabId;
      applyTabView(tabId, animate);
      notify();
    }

    tabs.forEach(t => {
      const id = "iui-tab-" + ++tabSerial;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "seg-btn";
      btn.id = id;
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-controls", id + "-panel");
      btn.dataset.tabId = t.id;
      const dot = document.createElement("span");
      dot.className = "px-dot";
      btn.appendChild(dot);
      btn.appendChild(document.createTextNode(t.label || t.id));
      btn.addEventListener("click", e => selectTab(t.id, e.detail !== 0));
      seg.appendChild(btn);
      btns.push(btn);

      const panel = document.createElement("section");
      panel.id = id + "-panel";
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", id);
      panel.tabIndex = 0;
      panel.dataset.tabPanel = t.id;
      panel.appendChild(buildElement(t.child));
      panelHost.appendChild(panel);
      panels.push(panel);
    });

    seg.addEventListener("keydown", e => {
      const idx = btns.findIndex(b => b.getAttribute("aria-selected") === "true");
      const next = choiceIndex(e, idx, btns.length, false);
      if (next < 0) return;
      e.preventDefault();
      selectTab(btns[next].dataset.tabId, false);
      btns[next].focus();
    });

    topbar.appendChild(seg);
    wrap.appendChild(topbar);
    wrap.appendChild(panelHost);

    const initId = (bind && state[bind]) || tabs[0].id;
    applyTabView(initId, false);
    if (bind) {
      subscribers.push(() => {
        const curBtn = btns.find(b => b.getAttribute("aria-selected") === "true");
        if (state[bind] && (!curBtn || curBtn.dataset.tabId !== String(state[bind]))) {
          applyTabView(String(state[bind]), false);
        }
      });
    }
    return wrap;
  }
""",
    "Slider": """\
  function buildSlider(p) {
    const bind = p.bind;
    const min = Number(p.min), max = Number(p.max), step = Number(p.step || 1);
    const keyStep = Number(p.keyStep || step);
    const unit = p.unit || "";
    const digits = n => String(n.toFixed(6)).replace(/0+$/, "").split(".")[1]?.length || 0;

    const wrap = document.createElement("div");
    wrap.className = "ctrl";
    const top = document.createElement("div");
    top.className = "ctrl-top";
    const nm = document.createElement("span");
    nm.className = "ctrl-name";
    nm.textContent = p.label || bind;
    const valEl = document.createElement("span");
    valEl.className = "ctrl-val";
    const buttons = stepper(valEl, [
      uiText("Уменьшить", "Decrease") + " · " + nm.textContent,
      uiText("Увеличить", "Increase") + " · " + nm.textContent,
    ], (direction, animate) => adjust(direction, step, animate));
    top.append(nm, buttons.group);

    const trk = document.createElement("div");
    trk.className = "trk";
    trk.setAttribute("role", "slider");
    trk.tabIndex = 0;
    trk.setAttribute("aria-label", p.label || bind);
    trk.setAttribute("aria-valuemin", String(min));
    trk.setAttribute("aria-valuemax", String(max));

    const rail = document.createElement("div");
    rail.className = "trk-rail";
    const fill = document.createElement("div");
    fill.className = "trk-fill";
    rail.appendChild(fill);
    const thumbWrap = document.createElement("div");
    thumbWrap.className = "trk-thumb-wrap";
    const thumb = document.createElement("div");
    thumb.className = "trk-thumb";
    thumbWrap.appendChild(thumb);
    trk.appendChild(rail);
    trk.appendChild(thumbWrap);
    wrap.appendChild(top);
    wrap.appendChild(trk);

    const THUMB = 18, HALF = THUMB / 2;
    trk.style.setProperty("--thumb", THUMB + "px");
    sliderAxes.set(bind, { label: nm.textContent, min, max, step });
    let dragVal = null, rendered;
    let activePtr = null;
    let grabOffset = 0;
    let downX = 0;
    let railTapPending = false;
    let squeeze = 0;

    function centerFor(val, w) {
      const ratio = Math.max(0, Math.min(1, (val - min) / (max - min)));
      return w > THUMB ? HALF + ratio * (w - THUMB) : HALF;
    }

    function syncValue(snapped) {
      const precision = Number.isInteger(p.precision) ? p.precision : digits(snapped);
      valEl.textContent = formatNum(snapped, precision, unit, "", "", p.unitForms);
      buttons.update(snapped <= min, snapped >= max);
      trk.setAttribute("aria-valuenow", String(snapped));
      trk.setAttribute("aria-valuetext", valEl.textContent);
      rendered = snapped;
    }

    function render(animate = false) {
      const snapped = snapSlider(Number(state[bind]), min, max, step);
      const w = trk.clientWidth;
      const cx = centerFor(dragVal ?? snapped, w);
      if (rendered !== snapped) syncValue(snapped);
      trk.classList.toggle("gliding", animate && dragVal === null);
      fill.style.transform = `scaleX(${(w > THUMB ? cx / w : 0).toFixed(5)})`;
      thumbWrap.style.transform = `translate3d(${cx.toFixed(2)}px, 0, 0)`;
      thumb.style.transform = squeeze && !motionPref.matches
        ? `scale(${1.08 - squeeze * 0.12}, ${1.08 + squeeze * 0.06})` : "";
    }

    function evalPtr(e) {
      const rect = trk.getBoundingClientRect();
      const travel = rect.width - THUMB;
      if (travel <= 0) return { val: Number(state[bind]), sq: 0 };
      const rawX = e.clientX - rect.left - grabOffset - HALF;
      const clamped = Math.max(0, Math.min(travel, rawX));
      const sq = Math.min(1, rubberband(rawX - clamped, 64, 0.55) / 36);
      return { val: min + (clamped / travel) * (max - min), sq };
    }

    function drag(value, pressure) {
      dragVal = value;
      squeeze = pressure;
      const snapped = snapSlider(value, min, max, step);
      if (state[bind] === snapped) render();
      else {
        state[bind] = snapped;
        notify();
      }
    }

    function startDrag(e) {
      activePtr = e.pointerId;
      downX = e.clientX;
      const box = thumbWrap.getBoundingClientRect();
      const dist = downX - (box.left + box.width / 2);
      railTapPending = Math.abs(dist) > 14;
      grabOffset = railTapPending ? 0 : dist;
      trk.dataset.dragging = "true";
      if (railTapPending) {
        state[bind] = snapSlider(evalPtr(e).val, min, max, step);
        notify(true);
      } else {
        // Grab the visible thumb, including during a glide. Avoid rounding
        // a stationary value through pixel coordinates on very fine grids.
        const moving = thumbWrap.getAnimations().length > 0;
        drag(moving ? evalPtr(e).val : Number(state[bind]), 0);
      }
    }

    trk.addEventListener("pointerdown", e => {
      if (activePtr !== null || !e.isPrimary || e.button !== 0) return;
      try { trk.setPointerCapture(e.pointerId); } catch { return; }
      startDrag(e);
    });

    trk.addEventListener("pointermove", e => {
      if (e.pointerId !== activePtr) return;
      if (railTapPending && Math.abs(e.clientX - downX) < 3) return;
      railTapPending = false;
      const res = evalPtr(e);
      drag(res.val, res.sq);
    });

    function endDrag(e) {
      if (e.pointerId !== activePtr) return;
      activePtr = null;
      grabOffset = 0;
      squeeze = 0;
      dragVal = null;
      delete trk.dataset.dragging;
      if (!railTapPending) render(true);
    }
    trk.addEventListener("pointerup", endDrag);
    trk.addEventListener("pointercancel", endDrag);
    trk.addEventListener("lostpointercapture", endDrag);

    function stopGlide() {
      trk.classList.remove("gliding");
      for (const node of [thumbWrap, fill]) {
        for (const effect of node.getAnimations()) effect.cancel();
      }
    }

    function adjust(direction, amount, animate = false) {
      if (activePtr !== null) return;
      const current = Number(state[bind]);
      let next = current + direction * amount;
      if (direction < 0 && current === max && amount === step) {
        // The last interval may be shorter than a full step.
        const distance = Math.round((max - min) * FP_SCALE);
        next = min + Math.floor((distance - 1) / Math.round(step * FP_SCALE)) * step;
      }
      state[bind] = snapSlider(next, min, max, step);
      if (!animate && trk.classList.contains("gliding")) stopGlide();
      notify(animate);
    }

    const keyDirections = new Map([
      ["ArrowLeft", -1], ["ArrowDown", -1], ["ArrowRight", 1], ["ArrowUp", 1], ["Home", -1], ["End", 1],
    ]);
    trk.addEventListener("keydown", e => {
      const direction = keyDirections.get(e.key);
      if (!direction) return;
      e.preventDefault();
      const boundary = e.key === "Home" || e.key === "End";
      const amount = keyStep * (e.shiftKey ? 5 : 1);
      adjust(direction, boundary ? max - min : amount);
    });

    motionPref.addEventListener("change", () => {
      if (!motionPref.matches) return;
      stopGlide();
      render();
    });
    if ("ResizeObserver" in window) new ResizeObserver(() => render()).observe(trk);
    subscribers.push((_, animate) => {
      if (rendered !== state[bind] || activePtr !== null) render(animate);
    });
    return wrap;
  }
""",
    "SegmentedControl": """\
  function buildSegmented(p) {
    const bind = p.bind;
    const opts = p.options || [];
    const isPreset = p.variant === "preset";
    const wrap = document.createElement("div");
    wrap.className = "iui-stack dir-horizontal gap-sm";
    if (p.label) {
      const lbl = document.createElement("span");
      lbl.className = "preset-label";
      lbl.textContent = p.label;
      wrap.appendChild(lbl);
    }
    const seg = document.createElement("div");
    seg.className = isPreset ? "preset-group" : "seg";
    seg.setAttribute("role", "radiogroup");
    seg.setAttribute("aria-label", p.label || uiText("Варианты", "Options"));
    const pill = document.createElement("span");
    pill.className = isPreset ? "preset-ink" : "seg-pill";
    pill.setAttribute("aria-hidden", "true");
    seg.appendChild(pill);

    const highlight = selectionIndicator(seg, pill);
    let lastVal = Symbol();
    const btns = opts.map(o => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = isPreset ? "preset-btn" : "seg-btn";
      b.setAttribute("role", "radio");
      b.textContent = o.label || String(o.value);
      b.addEventListener("click", e => {
        state[bind] = o.value;
        notify(e.detail !== 0);
      });
      seg.appendChild(b);
      return { btn: b, val: o.value };
    });

    seg.addEventListener("keydown", e => {
      const idx = Math.max(0, btns.findIndex(item => state[bind] === item.val));
      const next = choiceIndex(e, idx, btns.length);
      if (next < 0) return;
      e.preventDefault();
      if (idx === next) highlight(btns[next].btn);
      state[bind] = btns[next].val;
      notify();
      btns[next].btn.focus();
    });

    subscribers.push((_, animate) => {
      const selected = btns.findIndex(item => state[bind] === item.val);
      btns.forEach((item, index) => {
        const on = index === selected;
        item.btn.tabIndex = index === Math.max(0, selected) ? 0 : -1;
        item.btn.setAttribute("aria-checked", String(on));
        item.btn.classList.toggle("active", on);
      });
      if (state[bind] !== lastVal) {
        lastVal = state[bind];
        highlight(btns[selected]?.btn, animate);
      }
    });
    wrap.appendChild(seg);
    return wrap;
  }
""",
    "Toggle": """\
  function buildToggle(p) {
    const bind = p.bind;
    const onTxt = (p.label ? p.label + ": " : "") + (p.onLabel || (ru ? "вкл." : "on"));
    const offTxt = (p.label ? p.label + ": " : "") + (p.offLabel || (ru ? "выкл." : "off"));
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "toggle-btn";
    btn.setAttribute("role", "switch");
    const sOn = document.createElement("span");
    sOn.className = "dual-slot";
    sOn.textContent = onTxt;
    const sOff = document.createElement("span");
    sOff.className = "dual-slot";
    sOff.textContent = offTxt;
    btn.appendChild(sOn);
    btn.appendChild(sOff);
    btn.addEventListener("click", () => {
      state[bind] = !state[bind];
      notify();
    });
    subscribers.push(() => {
      const on = Boolean(state[bind]);
      btn.setAttribute("aria-checked", String(on));
      sOn.classList.toggle("off", !on);
      sOff.classList.toggle("off", on);
    });
    return btn;
  }
""",
    "PresetBar": """\
  function buildPresetBar(p) {
    const bar = document.createElement("div");
    bar.className = "preset-bar";
    const grp = document.createElement("div");
    grp.className = "preset-group";
    if (p.label) {
      const lbl = document.createElement("span");
      lbl.className = "preset-label";
      lbl.textContent = p.label;
      grp.appendChild(lbl);
    }
    const ink = document.createElement("span");
    ink.className = "preset-ink";
    ink.setAttribute("aria-hidden", "true");
    const highlight = selectionIndicator(grp, ink);
    const items = (p.presets || []).map(pr => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "preset-btn";
      b.textContent = pr.label || pr.id;
      b.addEventListener("click", e => {
        applyPresetValues(pr.values);
        notify(e.detail !== 0);
      });
      grp.appendChild(b);
      return { btn: b, values: pr.values || Object.create(null) };
    });
    grp.appendChild(ink);
    bar.appendChild(grp);
    if (p.hint) {
      const h = document.createElement("span");
      h.className = "preset-label";
      h.textContent = p.hint;
      bar.appendChild(h);
    }

    let selected;
    subscribers.push((_, animate) => {
      let active;
      for (const { btn, values } of items) {
        const match = Object.keys(values).every(k => state[k] === values[k]);
        btn.classList.toggle("active", match);
        btn.setAttribute("aria-pressed", String(match));
        if (match) active = btn;
      }
      if (selected !== active) highlight(active, animate);
      selected = active;
    });
    return bar;
  }
""",
    "CopyButton": """\
  function buildCopyButton(p) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "mini-btn";
    const sIdle = document.createElement("span");
    sIdle.className = "dual-slot";
    sIdle.textContent = p.label || (ru ? "Скопировать" : "copy");
    const sDone = document.createElement("span");
    sDone.className = "dual-slot off";
    sDone.textContent = p.copiedLabel || (ru ? "Скопировано" : "copied");
    btn.appendChild(sIdle);
    btn.appendChild(sDone);
    let timer = 0;
    btn.addEventListener("click", () => {
      let text = p.text;
      if (text == null) {
        const snap = Object.create(null);
        const keys = Array.isArray(p.stateKeys) ? p.stateKeys : Object.keys(state);
        keys.forEach(k => { if (Object.prototype.hasOwnProperty.call(state, k)) snap[k] = state[k]; });
        text = JSON.stringify(snap, null, 2);
      }
      copyString(String(text), () => {
        clearTimeout(timer);
        sIdle.classList.add("off");
        sDone.classList.remove("off");
        timer = setTimeout(() => {
          sDone.classList.add("off");
          sIdle.classList.remove("off");
        }, 1200);
      });
    });
    return btn;
  }
""",
}

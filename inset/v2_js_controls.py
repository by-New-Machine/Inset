"""Interactive control widgets for Intelligent UI v2 (Tabs, Slider, Segmented, Toggle, PresetBar, CopyButton)."""

from __future__ import annotations

JS_CONTROLS = {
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
      b.addEventListener("click", () => {
        if (b.getAttribute("aria-disabled") !== "true") move(i === 0 ? -1 : 1);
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

    const pillX = createSpring(0, 0.22, 1.0);
    let lastPillW = 0;
    springTargets.push({
      step(dt) {
        const mx = stepSpring(pillX, dt, reducedMotion);
        pill.style.transform = `translate3d(${pillX.val.toFixed(2)}px, 0, 0)`;
        return mx;
      }
    });

    const btns = [];
    const panels = [];
    const panelHost = document.createElement("div");
    panelHost.className = "iui-stack dir-vertical gap-md";

    function measurePill(snap) {
      const activeBtn = btns.find(b => b.getAttribute("aria-selected") === "true");
      if (!activeBtn || !activeBtn.offsetWidth) return;
      if (activeBtn.offsetWidth !== lastPillW) {
        lastPillW = activeBtn.offsetWidth;
        pill.style.width = lastPillW + "px";
      }
      pillX.target = activeBtn.offsetLeft;
      if (snap || reducedMotion) {
        snapSpring(pillX, pillX.target);
        pill.style.transform = `translate3d(${pillX.val.toFixed(2)}px, 0, 0)`;
      } else {
        driveSprings();
      }
      pill.classList.add("ready");
    }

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
      measurePill(!animate);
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

    if ("ResizeObserver" in window) {
      new ResizeObserver(() => measurePill(true)).observe(seg);
    }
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
    requestAnimationFrame(() => measurePill(true));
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
    ], direction => adjust(direction, step));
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
    const initVal = Number(state[bind]);
    const entry = {
      label: nm.textContent,
      spring: createSpring(initVal, 0.30, 1.0),
      visualVal: initVal,
      active: false,
      min,
      max,
      step,
      eps: Math.max(0.001, (max - min) * 0.0005),
    };
    sliderSprings.set(bind, entry);

    let activePtr = null;
    let grabOffset = 0;
    let downX = 0;
    let railTapPending = false;
    let squeeze = 0;

    function centerFor(val, w) {
      const ratio = Math.max(0, Math.min(1, (val - min) / (max - min)));
      return w > THUMB ? HALF + ratio * (w - THUMB) : HALF;
    }

    function render() {
      const snapped = snapSlider(Number(state[bind]), min, max, step);
      const vis = (activePtr !== null || entry.active) ? entry.visualVal : snapped;
      const precision = Number.isInteger(p.precision) ? p.precision : digits(snapped);
      valEl.textContent = formatNum(snapped, precision, unit, "", "", p.unitForms);
      buttons.update(snapped <= min, snapped >= max);
      trk.setAttribute("aria-valuenow", String(snapped));
      trk.setAttribute("aria-valuetext", valEl.textContent);
      const w = trk.clientWidth;
      if (w > THUMB) {
        const cx = centerFor(vis, w);
        fill.style.transform = `scaleX(${(cx / w).toFixed(4)})`;
        thumbWrap.style.transform = `translate3d(${cx.toFixed(2)}px, 0, 0)`;
      } else {
        const ratio = Math.max(0, Math.min(1, (vis - min) / (max - min)));
        fill.style.transform = `scaleX(${ratio.toFixed(4)})`;
        thumbWrap.style.transform = `translate3d(${HALF}px, 0, 0)`;
      }
      if (!reducedMotion && squeeze > 0.005) {
        const sx = (1.1 - squeeze * 0.14).toFixed(3);
        const sy = (1.1 + squeeze * 0.08).toFixed(3);
        thumb.style.transform = `scale(${sx}, ${sy})`;
      } else {
        thumb.style.transform = "";
      }
    }

    function evalPtr(e, useOffset) {
      const rect = trk.getBoundingClientRect();
      const travel = rect.width - THUMB;
      if (travel <= 0) return { val: Number(state[bind]), sq: 0 };
      const rawX = e.clientX - rect.left - (useOffset ? grabOffset : 0) - HALF;
      const clamped = Math.max(0, Math.min(travel, rawX));
      const over = rawX < 0 ? -rawX : rawX > travel ? rawX - travel : 0;
      const sq = over > 0 ? Math.min(1, rubberband(over, 64, 0.55) / 36) : 0;
      return { val: min + (clamped / travel) * (max - min), sq };
    }

    trk.addEventListener("pointerdown", e => {
      if (activePtr !== null) return;
      activePtr = e.pointerId;
      downX = e.clientX;
      trk.dataset.dragging = "true";
      trk.setPointerCapture(e.pointerId);
      interruptAllSliderSprings(bind);
      const rect = trk.getBoundingClientRect();
      const dist = (e.clientX - rect.left) - centerFor(Number(state[bind]), rect.width);
      if (Math.abs(dist) <= 14) {
        grabOffset = dist;
        railTapPending = false;
        entry.active = false;
        snapSpring(entry.spring, Number(state[bind]));
      } else {
        grabOffset = 0;
        railTapPending = true;
        const target = snapSlider(evalPtr(e, false).val, min, max, step);
        entry.spring.val = Number(state[bind]);
        entry.spring.target = target;
        entry.active = true;
        driveSprings();
      }
    });

    trk.addEventListener("pointermove", e => {
      if (e.pointerId !== activePtr) return;
      if (railTapPending && Math.abs(e.clientX - downX) < 3) return;
      railTapPending = false;
      entry.active = false;
      const res = evalPtr(e, true);
      squeeze = res.sq;
      entry.visualVal = res.val;
      const snapped = snapSlider(res.val, min, max, step);
      state[bind] = snapped;
      snapSpring(entry.spring, snapped);
      notify();
    });

    const endDrag = e => {
      if (e.pointerId !== activePtr) return;
      activePtr = null;
      grabOffset = 0;
      squeeze = 0;
      delete trk.dataset.dragging;
      if (!entry.active) {
        const snapped = snapSlider(Number(state[bind]), min, max, step);
        entry.visualVal = snapped;
        state[bind] = snapped;
        snapSpring(entry.spring, snapped);
        notify();
      } else {
        render();
      }
    };
    trk.addEventListener("pointerup", endDrag);
    trk.addEventListener("pointercancel", endDrag);

    function adjust(direction, amount) {
      if (activePtr !== null) return;
      interruptAllSliderSprings();
      const current = Number(state[bind]);
      let next = current + direction * amount;
      if (direction < 0 && current === max && amount === step) {
        // The last interval may be shorter than a full step.
        const distance = Math.round((max - min) * FP_SCALE);
        next = min + Math.floor((distance - 1) / Math.round(step * FP_SCALE)) * step;
      }
      state[bind] = snapSlider(next, min, max, step);
      snapSpring(entry.spring, state[bind]);
      notify();
    }

    trk.addEventListener("keydown", e => {
      const amount = keyStep * (e.shiftKey ? 5 : 1);
      if (e.key === "ArrowLeft" || e.key === "ArrowDown") adjust(-1, amount);
      else if (e.key === "ArrowRight" || e.key === "ArrowUp") adjust(1, amount);
      else if (e.key === "Home") adjust(-1, max - min);
      else if (e.key === "End") adjust(1, max - min);
      else return;
      e.preventDefault();
    });

    if ("ResizeObserver" in window) new ResizeObserver(render).observe(trk);
    subscribers.push(render);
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

    const pillX = createSpring(0, 0.22, 1.0);
    let lastW = 0;
    springTargets.push({
      step(dt) {
        const mx = stepSpring(pillX, dt, reducedMotion);
        pill.style.transform = isPreset
          ? `translate3d(${pillX.val.toFixed(2)}px, 0, 0) scaleX(${Math.max(1, lastW).toFixed(2)})`
          : `translate3d(${pillX.val.toFixed(2)}px, 0, 0)`;
        return mx;
      }
    });

    function syncPill(snap) {
      const active = btns.find(item => state[bind] === item.val);
      if (!active || !active.btn.offsetWidth) {
        pill.style.opacity = "0";
        return;
      }
      lastW = active.btn.offsetWidth;
      if (!isPreset) pill.style.width = lastW + "px";
      pill.style.opacity = "1";
      pillX.target = active.btn.offsetLeft;
      if (snap || reducedMotion) {
        snapSpring(pillX, pillX.target);
        pill.style.transform = isPreset
          ? `translate3d(${pillX.val.toFixed(2)}px, 0, 0) scaleX(${Math.max(1, lastW).toFixed(2)})`
          : `translate3d(${pillX.val.toFixed(2)}px, 0, 0)`;
      } else {
        driveSprings();
      }
      pill.classList.add("ready");
    }

    let lastVal = Symbol();
    const btns = opts.map(o => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = isPreset ? "preset-btn" : "seg-btn";
      b.setAttribute("role", "radio");
      b.textContent = o.label || String(o.value);
      b.addEventListener("click", e => {
        interruptAllSliderSprings();
        state[bind] = o.value;
        lastVal = o.value;
        syncPill(e.detail === 0);
        notify();
      });
      seg.appendChild(b);
      return { btn: b, val: o.value };
    });

    seg.addEventListener("keydown", e => {
      const idx = Math.max(0, btns.findIndex(item => state[bind] === item.val));
      const next = choiceIndex(e, idx, btns.length);
      if (next < 0) return;
      e.preventDefault();
      interruptAllSliderSprings();
      state[bind] = btns[next].val;
      lastVal = btns[next].val;
      syncPill(true);
      notify();
      btns[next].btn.focus();
    });

    if ("ResizeObserver" in window) new ResizeObserver(() => syncPill(true)).observe(seg);
    subscribers.push(() => {
      const selected = btns.findIndex(item => state[bind] === item.val);
      btns.forEach((item, index) => {
        const on = index === selected;
        item.btn.tabIndex = index === Math.max(0, selected) ? 0 : -1;
        item.btn.setAttribute("aria-checked", String(on));
        item.btn.classList.toggle("active", on);
      });
      if (state[bind] !== lastVal) {
        lastVal = state[bind];
        syncPill(true);
      }
    });
    requestAnimationFrame(() => syncPill(true));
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
    const inkX = createSpring(0, 0.22, 1.0);
    const inkW = createSpring(32, 0.22, 1.0);
    springTargets.push({
      step(dt) {
        const mx = stepSpring(inkX, dt, reducedMotion);
        const mw = stepSpring(inkW, dt, reducedMotion);
        ink.style.transform = `translate3d(${inkX.val.toFixed(2)}px, 0, 0) scaleX(${Math.max(1, inkW.val).toFixed(2)})`;
        return mx || mw;
      }
    });

    let springTargetBtn = null;
    const items = (p.presets || []).map(pr => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "preset-btn";
      b.textContent = pr.label || pr.id;
      b.addEventListener("click", e => {
        const animate = e.detail !== 0 && !reducedMotion;
        const vals = pr.values || Object.create(null);
        interruptAllSliderSprings();
        let anySpring = false;
        for (const k of Object.keys(vals)) {
          const entry = sliderSprings.get(k);
          if (animate && entry) {
            entry.spring.val = Number(state[k]);
            entry.spring.target = Number(vals[k]);
            entry.active = true;
            anySpring = true;
          } else {
            state[k] = vals[k];
            if (entry) { entry.visualVal = Number(vals[k]); snapSpring(entry.spring, Number(vals[k])); }
          }
        }
        springTargetBtn = anySpring ? b : null;
        items.forEach(it => it.btn.classList.toggle("active", it.btn === b));
        moveInkTo(b, !animate);
        if (anySpring) driveSprings();
        else notify();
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

    function moveInkTo(activeBtn, snap) {
      if (!activeBtn || !activeBtn.offsetWidth) {
        ink.style.opacity = "0";
        return;
      }
      ink.style.opacity = "1";
      inkX.target = activeBtn.offsetLeft;
      inkW.target = activeBtn.offsetWidth;
      if (snap || reducedMotion) {
        snapSpring(inkX, inkX.target);
        snapSpring(inkW, inkW.target);
        ink.style.transform = `translate3d(${inkX.val.toFixed(2)}px, 0, 0) scaleX(${Math.max(1, inkW.val).toFixed(2)})`;
      } else {
        driveSprings();
      }
    }

    function syncInk(snap) {
      const anyActiveSpring = Array.from(sliderSprings.values()).some(e => e.active);
      if (anyActiveSpring && springTargetBtn) return;
      springTargetBtn = null;
      let activeBtn = null;
      for (const it of items) {
        const match = Object.keys(it.values).every(k => {
          const sv = state[k], pv = it.values[k];
          return typeof sv === "number" && typeof pv === "number" ? Math.abs(sv - pv) < 1e-4 : sv === pv;
        });
        it.btn.classList.toggle("active", match);
        if (match) activeBtn = it.btn;
      }
      moveInkTo(activeBtn, snap);
    }

    if ("ResizeObserver" in window) new ResizeObserver(() => syncInk(true)).observe(grp);
    subscribers.push(() => syncInk(true));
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

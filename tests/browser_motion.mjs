import assert from "node:assert/strict";

// Two otherwise identical streams in the same page. Advance both by half a
// second, giving the second stream twice as many frames as the first.
export function controlClock() {
  const pending = new Map();
  let serial = 0;
  window.requestAnimationFrame = fn => {
    pending.set(++serial, fn);
    return serial;
  };
  window.cancelAnimationFrame = id => pending.delete(id);
  window.pendingFrames = () => pending.size;
  window.advanceBoth = () => {
    const [a, b] = document.querySelectorAll("canvas");
    const start = a.toDataURL();
    const ids = [...pending.keys()];
    function tick(index, ts) {
      const callback = pending.get(ids[index]);
      pending.delete(ids[index]);
      callback(ts);
      ids[index] = serial;
    }
    for (let frame = 0; frame <= 60; frame++) {
      const ts = 1000 + frame * 1000 / 120;
      if (frame % 2 === 0) tick(0, ts);
      tick(1, ts);
    }
    return [start !== a.toDataURL(), a.toDataURL() === b.toDataURL()];
  };
}

async function checkClock(evaluate, setMotion) {
  assert.equal(await evaluate("pendingFrames()"), 2);
  assert.deepEqual(await evaluate("advanceBoth()"), [true, true], "frame rate must not change playback speed");
  async function change(mode) {
    await evaluate(`window.changed = new Promise(done =>
      matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", () => done(true), { once: true })
    ); true`);
    await setMotion(mode);
    await evaluate("changed");
  }
  try {
    await evaluate('document.querySelector(".pixel-strip-wrap button").click()');
    assert.equal(await evaluate("pendingFrames()"), 1, "pause only the selected stream");
    await change("reduce");
    assert.equal(await evaluate("pendingFrames()"), 0, "stop idle frames immediately on reduced motion");
    assert.ok(await evaluate(`(() => {
      const a = document.querySelector("canvas");
      const before = a.toDataURL();
      document.querySelector(".pixel-strip-wrap button").click();
      return before !== a.toDataURL() && pendingFrames() === 0;
    })()`), "a manual step should draw once without restarting autoplay");
    await change("no-preference");
    assert.equal(await evaluate("pendingFrames()"), 1, "restore playback without forgetting a manual pause");
  } finally { await setMotion("no-preference"); }
}

// Inspect the exact first frame and interrupt a transition at a known fraction.
// No timer or assumption about the display's refresh rate.
function choices() {
  const [a, b] = document.querySelectorAll('[role="tab"]');
  const pill = document.querySelector(".seg-pill");
  const width = () => pill.getBoundingClientRect().width;
  const click = btn => btn.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
  const first = width();
  click(b);
  const atClick = width();
  const selected = b.getAttribute("aria-selected");
  for (const effect of pill.getAnimations()) {
    effect.pause();
    effect.currentTime = effect.effect.getTiming().duration * 0.3;
  }
  const mid = width();
  click(a);
  const onReturn = width();
  for (const effect of pill.getAnimations()) effect.finish();
  const final = width();
  click(b);
  for (const effect of pill.getAnimations()) effect.finish();
  return { first, atClick, mid, onReturn, final, last: width(), selected };
}

function prepareTrack() {
  const el = document.querySelector(".trk");
  const r = el.getBoundingClientRect();
  const thumb = el.querySelector(".trk-thumb-wrap");
  window.thumbX = () => {
    const b = thumb.getBoundingClientRect();
    return b.left + b.width / 2;
  };
  el.addEventListener("pointerdown", () => { window.onPress = thumbX(); }, true);
  window.freeze = () => el.addEventListener("pointerdown", () => {
    window.jump = Math.abs(thumbX() - window.onPress);
    window.immediate = [el.getAttribute("aria-valuenow"), document.querySelector(".kpi-v").textContent.trim()];
    for (const node of [thumb, el.querySelector(".trk-fill")]) {
      for (const effect of node.getAnimations()) {
        effect.pause();
        effect.currentTime = effect.effect.getTiming().duration * 0.25;
      }
    }
  }, { once: true });
  return { x: r.left + 9 + 0.8 * (r.width - 18), y: r.top + r.height / 2, start: thumbX(), end: r.right - 9 };
}

async function checkRail(evaluate, mouse, setMotion) {
  const box = await evaluate(`(${prepareTrack.toString()})()`);
  const tap = async (x = box.x) => {
    await evaluate("freeze()");
    await mouse("mousePressed", x, box.y);
    await mouse("mouseReleased", x, box.y);
    assert.ok(await evaluate("jump < 1"), "the thumb must start from its visible position even on reversal");
  };
  await tap();
  assert.deepEqual(await evaluate("immediate"), ["800", "4000 MB"], "commit the result on press before the thumb moves");
  const mid = await evaluate("thumbX()");
  assert.ok(mid > box.start + 14 && mid < box.x - 2, "the thumb should move between the two positions");
  await mouse("mousePressed", mid, box.y);
  assert.ok(Math.abs(await evaluate("thumbX()") - mid) < 1, "grabbing a moving thumb must freeze it in place");
  await mouse("mouseMoved", mid - 24, box.y);
  assert.ok(Math.abs(await evaluate("thumbX()") - mid + 24) < 1, "a drag should track the pointer directly");
  await mouse("mouseReleased", mid - 24, box.y);
  await tap(box.end);
  await evaluate('document.querySelector(".trk").dispatchEvent(new KeyboardEvent("keydown", {key: "End"}))');
  const end = await evaluate(`[thumbX(), window.immediate, document.querySelector(".trk").className, document.querySelector(".trk-thumb-wrap").getAnimations().length]`);
  assert.ok(Math.abs(end[0] - box.end) < 1, "End should settle even if the target has not changed " + JSON.stringify({ box, end }));
  await tap(box.start);
  await tap();
  await setMotion("reduce");
  await evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))");
  const settled = await evaluate(`[thumbX(), window.immediate, document.querySelector(".trk").className, matchMedia("(prefers-reduced-motion: reduce)").matches, document.querySelector(".trk-thumb-wrap").getAnimations().length]`);
  assert.ok(Math.abs(settled[0] - box.x) < 1, "a live reduced-motion change must settle the thumb " + JSON.stringify({ box, settled }));
}

function applyPreset() {
  document.querySelectorAll('[role="tab"]')[1].click();
  const button = document.querySelector(".preset-btn");
  button.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
  return [...document.querySelectorAll(".trk")].map(el => el.getAttribute("aria-valuenow"));
}

function switchDetails(narrow) {
  const grid = document.querySelector(".reader-grid");
  const [a, b] = grid.querySelectorAll(".list-row");
  const back = grid.querySelector(".list-back");
  const index = grid.querySelector(".list-index");
  const detail = grid.querySelector(".list-detail");
  const active = el => el.getAnimations().filter(fx => fx.playState === "running").length;
  const click = btn => btn.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
  if (narrow) back.click();
  const top = grid.querySelector(".list-scroll").scrollTop;
  click(b);
  const started = active(detail);
  if (narrow) click(back);
  else click(a);
  const interrupted = [active(detail), active(index)];
  const restored = !narrow || (document.activeElement === b && grid.querySelector(".list-scroll").scrollTop === top);
  click(b);
  const last = [active(detail), active(index)];
  const selected = b.getAttribute("aria-current") === "true";
  if (narrow) back.click();
  else a.click();
  return { started, interrupted, restored, last, selected, keyboard: active(index) + active(detail) };
}

function settleChoice(isGrid) {
  const group = document.querySelector(isGrid ? '[role="listbox"]' : '[role="radiogroup"]');
  const items = group.querySelectorAll("button");
  const indicator = isGrid ? group.parentElement.querySelector(".pipe-glider") : group.querySelector(".seg-pill");
  const moving = () => indicator.getAnimations().filter(fx => fx.effect.getKeyframes().some(k => k.transform)).length;
  const result = [];
  for (const [button, key] of [[items[0], "Home"], [items[items.length - 1], "End"]]) {
    button.dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
    result.push(moving());
    button.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    result.push(moving());
    for (const effect of indicator.getAnimations()) effect.finish();
  }
  return result;
}

export async function checkMotion(fixture, width, evaluate, mouse, setMotion) {
  if (fixture === "demo.html" || fixture === "extra.html") {
    const active = await evaluate(`(${settleChoice.toString()})(${fixture === "demo.html"})`);
    assert.deepEqual(active, [1, 0, 1, 0], "Home and End must settle a highlight even at the current selection");
  }
  if (fixture === "clock.html") await checkClock(evaluate, setMotion);
  if (fixture === "guide.html") {
    const narrow = width < 500;
    const run = () => evaluate(`(${switchDetails.toString()})(${narrow})`);
    const first = await run();
    assert.deepEqual(first, {
      started: 1, interrupted: narrow ? [0, 1] : [1, 0], restored: true,
      last: [1, 0], selected: true, keyboard: 0,
    });
    try {
      await setMotion("reduce");
      assert.deepEqual(await run(), {
        started: 0, interrupted: [0, 0], restored: true, last: [0, 0], selected: true, keyboard: 0,
      });
    } finally { await setMotion("no-preference"); }
  }
  if (fixture === "simulator.html") {
    try { await checkRail(evaluate, mouse, setMotion); }
    finally { await setMotion("no-preference"); }
  }
  if (fixture === "demo.html") {
    const result = await evaluate(`(${applyPreset.toString()})()`);
    assert.deepEqual(result, ["15", "600"], "a preset updates all its controls in one action");
  }
  if (fixture === "compare.html") {
    const p = await evaluate(`(${choices.toString()})()`);
    assert.equal(p.selected, "true", "changing a tab must switch content immediately");
    assert.ok(Math.abs(p.atClick - p.first) < 1, "the highlight must start at the previous width");
    assert.ok(p.first < p.mid && p.mid < p.last, "the width should follow the highlight in motion");
    assert.ok(Math.abs(p.onReturn - p.mid) < 1 && Math.abs(p.first - p.final) < 1, "reversing a selection should be continuous");
  }
}

#!/usr/bin/env node
/**
 * Zero-dependency headless Chromium CDP smoke test for Intelligent UI v2 HTML files.
 * Exits 0 on pass, 1 on failure, 77 when no local Chromium/Chrome binary is found.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { checkMotion, controlClock } from "./browser_motion.mjs";

const CMD_TIMEOUT_MS = 10000;
const LOAD_TIMEOUT_MS = 10000;
const STOP_TIMEOUT_MS = 4000;

function findChromium() {
  if (process.env.CHROME_BIN) {
    return fs.existsSync(process.env.CHROME_BIN) ? process.env.CHROME_BIN : null;
  }
  const systemBins = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
  ];
  return systemBins.find(p => fs.existsSync(p)) || cachedChromium();
}

function cachedChromium() {
  const cacheRoots = [
    path.join(os.homedir(), "Library", "Caches", "ms-playwright"),
    path.join(os.homedir(), ".cache", "ms-playwright"),
  ];
  for (const root of cacheRoots) {
    if (!fs.existsSync(root)) continue;
    const dirs = fs.readdirSync(root).filter(d => d.startsWith("chromium_headless_shell-")).sort().reverse();
    for (const d of dirs) {
      const base = path.join(root, d);
      for (const sub of fs.readdirSync(base)) {
        const cand = path.join(base, sub, "chrome-headless-shell");
        if (fs.existsSync(cand)) return cand;
      }
    }
  }
  return null;
}

function launchBrowser(bin, userDataDir) {
  return spawn(bin, [
    "--headless",
    "--remote-debugging-port=0",
    `--user-data-dir=${userDataDir}`,
    // A temporary profile alone still asks macOS for a keychain entry.
    "--use-mock-keychain",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-gpu",
    "--disable-background-networking",
  ], { stdio: ["ignore", "ignore", "pipe"] });
}

function devToolsEndpoint(proc) {
  return new Promise((resolve, reject) => {
    let buf = "";
    const timer = setTimeout(() => fail(new Error("Timed out waiting for Chromium DevTools endpoint")), 15000);
    function fail(error) {
      clearTimeout(timer);
      reject(error);
    }
    proc.once("error", fail);
    proc.once("exit", code => fail(new Error(`Chromium exited early (${code}): ${buf.slice(0, 300)}`)));
    function readEndpoint(chunk) {
      buf = (buf + chunk.toString("utf8")).slice(-8192);
      const match = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (!match) return;
      clearTimeout(timer);
      proc.stderr.off("data", readEndpoint);
      proc.stderr.resume();
      resolve(match[1]);
    }
    proc.stderr.on("data", readEndpoint);
  });
}

function waitForExit(proc, timeout) {
  if (proc.exitCode !== null || proc.signalCode !== null) return Promise.resolve(true);
  return new Promise(resolve => {
    const exited = () => { clearTimeout(timer); resolve(true); };
    const timer = setTimeout(() => { proc.off("exit", exited); resolve(false); }, timeout);
    proc.once("exit", exited);
  });
}

async function stopBrowser(proc, cdp) {
  if (!proc?.pid) return;
  try {
    if (cdp) {
      // Let Chrome drain its renderers and profile before falling back to signals.
      const close = cdp.send("Browser.close").catch(() => {});
      const exited = await waitForExit(proc, STOP_TIMEOUT_MS);
      cdp.close();
      await close;
      if (exited) return;
    }
    for (const signal of ["SIGTERM", "SIGKILL"]) {
      if (proc.exitCode !== null || proc.signalCode !== null) return;
      proc.kill(signal);
      if (await waitForExit(proc, STOP_TIMEOUT_MS)) return;
    }
    throw new Error("Chromium failed to stop");
  } finally {
    proc.stderr.destroy();
  }
}

class CdpClient {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();
    const abortAll = reason => {
      for (const [id, entry] of this.pending.entries()) {
        clearTimeout(entry.timer);
        entry.reject(new Error(reason));
        this.pending.delete(id);
      }
    };
    ws.addEventListener("close", () => abortAll("CDP WebSocket closed"));
    ws.addEventListener("error", ev => abortAll(`CDP WebSocket error: ${ev.message || "unknown"}`));
    ws.addEventListener("message", ev => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const entry = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        clearTimeout(entry.timer);
        if (msg.error) entry.reject(new Error(msg.error.message || JSON.stringify(msg.error)));
        else entry.resolve(msg.result);
      } else if (msg.method) {
        for (const fn of [...(this.listeners.get(msg.method) || [])]) fn(msg.params, msg.sessionId);
      }
    });
  }
  static async connect(wsUrl) {
    const ws = new WebSocket(wsUrl);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        try { ws.close(); } catch (_) {}
        reject(new Error("Timed out connecting to CDP WebSocket"));
      }, CMD_TIMEOUT_MS);
      ws.addEventListener("open", () => { clearTimeout(timer); resolve(); }, { once: true });
      ws.addEventListener("error", e => { clearTimeout(timer); reject(new Error(`WS error: ${e.message || e}`)); }, { once: true });
    });
    return new CdpClient(ws);
  }
  on(method, fn) {
    if (!this.listeners.has(method)) this.listeners.set(method, new Set());
    this.listeners.get(method).add(fn);
    return () => this.off(method, fn);
  }
  off(method, fn) {
    this.listeners.get(method)?.delete(fn);
  }
  send(method, params = {}, sessionId = undefined) {
    const id = this.nextId++;
    const payload = sessionId ? { id, method, params, sessionId } : { id, method, params };
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`CDP command timed out: ${method}`));
      }, CMD_TIMEOUT_MS);
      this.pending.set(id, { resolve, reject, timer });
      try {
        this.ws.send(JSON.stringify(payload));
      } catch (err) {
        clearTimeout(timer);
        this.pending.delete(id);
        reject(err);
      }
    });
  }
  close() {
    try { this.ws.close(); } catch (_) {}
  }
}

// Run in the fixture document so the checks exercise the actual slider bindings.
async function readPlots() {
  const [model, pole, series, flat, single, precise, startGap, free] = document.querySelectorAll(".plot-svg");
  const key = (el, k) => el.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));
  const read = el => (el.getAttribute("aria-valuetext") || "").replaceAll(/\s+/g, " ");
  const initial = read(model);
  const sliderStart = read(document.querySelector(".trk"));
  const explicitPrecision = read(document.querySelectorAll(".trk")[1]);
  const tail = document.querySelectorAll(".ctrl")[2];
  const tailSlider = tail.querySelector(".trk");
  const partialStep = [...tail.querySelectorAll("button")].map(b => {
    b.click();
    return tailSlider.getAttribute("aria-valuenow");
  });
  key(model, "ArrowRight");
  const fraction = read(model);
  const sliderNext = read(document.querySelector(".trk"));
  key(document.querySelectorAll(".trk")[1], "End");
  const changedScale = read(model);
  key(model, "ArrowRight");
  const gap = read(pole);
  const path = series.querySelector(".plot-line");
  const before = path.getAttribute("d");
  const latest = read(series);
  const chart = series.parentElement;
  const delta = getComputedStyle(chart.querySelector(".plot-change"));
  const matchesAmount = delta.fontFamily === getComputedStyle(chart.querySelector(".plot-number")).fontFamily;
  const gaps = chart.querySelector(".plot-gaps")?.innerText;
  const top = series.getBoundingClientRect().top;
  key(series, "ArrowLeft");
  const negative = read(series);
  key(series, "ArrowLeft");
  const missing = read(series);
  const shift = series.getBoundingClientRect().top - top;
  key(series, "ArrowLeft");
  const zero = read(series);
  key(series, "Home");
  const first = read(series);
  key(series, "End");
  series.style.display = "none";
  series.dispatchEvent(new PointerEvent("pointermove", { pointerType: "mouse", clientX: 0 }));
  series.style.display = "";
  const visibleTicks = () => [...precise.querySelectorAll("text")].filter(el => el.style.visibility !== "hidden");
  const labels = visibleTicks().map(el => el.textContent.replaceAll(/\s/g, ""));
  precise.style.width = "232px";
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  const axisWidth = precise.viewBox.baseVal.width;
  const leftTick = visibleTicks().find(el => el.textContent === "До");
  const rightTick = precise.querySelector(".plot-tick");
  const tickGap = leftTick && rightTick.getBoundingClientRect().left - leftTick.getBoundingClientRect().right;
  const from = precise.getBoundingClientRect().left;
  precise.dispatchEvent(new PointerEvent("pointermove", { pointerType: "mouse", clientX: from + 1 }));
  const hover = read(precise);
  precise.style.width = "95%";
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  const resized = read(precise);
  key(precise, "ArrowRight");
  precise.dispatchEvent(new PointerEvent("pointerleave", { pointerType: "mouse" }));
  key(free, "ArrowRight");
  const cursor = free.getAttribute("aria-valuenow");
  const dependent = document.querySelector(".formula-inline strong").textContent;
  key(free, "End");
  return {
    cursor, dependent, partialStep, end: free.getAttribute("aria-valuenow"),
    labels, axisWidth, tickGap, hover, resized, next: read(precise), startGap: read(startGap),
    initial, sliderStart, sliderNext, explicitPrecision, fraction, changedScale, gap, poleX: pole.getAttribute("aria-valuenow"), shift,
    latest, negative, missing, zero, first, last: read(series), matchesAmount, gaps,
    unchanged: path === series.querySelector(".plot-line") && path.getAttribute("d") === before,
    segments: (before.match(/M/g) || []).length, flat: read(flat), single: single.getAttribute("role"),
    badCoords: [...document.querySelectorAll(".plot-svg")].some(el => /NaN|Infinity/.test(el.outerHTML)),
  };
}

function readTable() {
  const table = document.querySelector(".em-table");
  function rightEdge(cell) {
    const range = document.createRange();
    range.selectNodeContents(cell);
    return range.getBoundingClientRect().right;
  }
  const aligned = () => {
    const head = table.querySelector("th.r button");
    const cell = table.tBodies[0].rows[0].cells[head.parentNode.cellIndex];
    return Math.abs(rightEdge(head) - rightEdge(cell)) <= 1;
  };
  const sort = index => {
    table.querySelectorAll(".tbl-sort")[index].click();
    return [...table.tBodies[0].rows].map(row => row.cells[index].textContent);
  };
  if (document.documentElement.lang === "en") return { times: sort(0) };
  const before = aligned(), times = sort(1);
  return { times, aligned: before && aligned(), reversed: sort(1), counts: sort(2), ids: sort(3) };
}

async function readDrawings() {
  const tabs = [...document.querySelectorAll('[role="tab"]')];
  const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const show = async i => {
    tabs[i].click();
    await frames();
    return document.querySelector("[data-tab-panel]:not(.iui-hidden) .lab");
  };
  const key = (node, k) => node.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));
  const result = root => root.querySelector("output").textContent.replaceAll(/\s+/g, " ");
  const a = await show(0);
  const title = a.querySelector(".lab-title").textContent;
  const initial = result(a);
  const inset = a.querySelector('[data-control="inset"]');
  key(inset, "ArrowRight");
  const changed = result(a);
  const spring = await show(1);
  const play = spring.querySelector(".lab-play");
  const time = spring.querySelector(".lab-time");
  const wire = spring.querySelector(".lab-coil");
  const before = wire.getAttribute("d");
  key(time, "Home");
  const moved = wire.getAttribute("d") !== before;
  const start = time.getAttribute("aria-valuetext");
  key(time, "End");
  const end = time.getAttribute("aria-valuetext");
  play.click();
  const running = Boolean(spring.dataset.playing);
  const ease = await show(2);
  const firstHandle = ease.querySelector('[data-control="x1"]').getAttribute("aria-valuetext");
  const hiddenStopped = !spring.dataset.playing;
  const panel = ease.querySelector(".lab-sheet");
  const movie = ease.querySelector(".lab-time");
  key(movie, "Home");
  const closed = panel.getAttribute("transform");
  key(movie, "End");
  const open = panel.getAttribute("transform");
  const screen = ease.querySelector(".lab-frame").getBoundingClientRect();
  const bounds = ease.querySelector(".lab-bezier").getBoundingClientRect();
  const other = result(await show(3));
  tabs[3].focus();
  key(tabs[3], "ArrowRight");
  const first = tabs[0];
  const roving = document.activeElement === first && first.tabIndex === 0 && tabs[3].tabIndex === -1;
  const linked = tabs.every(btn => {
    const pane = document.getElementById(btn.getAttribute("aria-controls"));
    return pane?.getAttribute("role") === "tabpanel" && pane.getAttribute("aria-labelledby") === btn.id
      && (btn.getAttribute("aria-selected") === "true") === Boolean(pane.offsetWidth);
  });
  const saved = result(await show(0));
  key(inset, "End");
  const clamped = result(a);
  a.querySelector(".lab-reset").click();
  return {
    title, initial, changed, other, saved, clamped, reset: result(a), moved, start, end, running, hiddenStopped, roving, linked,
    firstHandle, phoneInView: screen.top >= bounds.top && screen.bottom <= bounds.bottom,
    closed, open, oldSteps: document.querySelectorAll(".bp-step").length,
    invalid: [...document.querySelectorAll(".lab svg")].some(el => /NaN|Infinity/.test(el.outerHTML)),
  };
}

async function checkDrawings(evaluate) {
  const r = await evaluate("(" + readDrawings.toString() + ")()");
  assert.match(r.title, /Nested radii/);
  assert.deepEqual([r.initial, r.changed, r.other, r.saved, r.clamped, r.reset],
    ["9 px", "8 px", "12 px", "8 px", "0 px", "9 px"]);
  assert.ok(r.moved && r.running && r.hiddenStopped, "motion should stop on a hidden tab");
  assert.match(r.start, /0 ms.*-1/);
  assert.match(r.end, /1600 ms/);
  assert.ok(r.phoneInView);
  assert.equal(r.firstHandle, "0.32");
  assert.notEqual(r.closed, r.open);
  assert.equal(r.invalid, false);
  assert.ok(r.roving && r.linked, "a keyboard-selected tab must point to its visible panel");
  assert.equal(r.oldSteps, 2);
}

async function checkGesture(fixture, evaluate, mouse) {
  const target = {
    "tpl-lab.html": '[data-handle="inset"]',
    "tpl-spring.html": '[data-handle="mass"]',
    "tpl-ease.html": '[data-handle="x1"]',
  }[fixture];
  if (!target) return;
  const { x, y } = await evaluate('(() => { const r = document.querySelector(' + JSON.stringify(target)
    + ').getBoundingClientRect(); return {x:r.x+r.width/2, y:r.y+r.height/2}; })()');
  const read = 'Array.from(document.querySelectorAll(".lab-dial, .lab-time"), n => n.getAttribute("aria-valuenow"))';
  const values = await evaluate(read);
  await mouse("mousePressed", x, y);
  await mouse("mouseMoved", x + 24, y);
  await mouse("mouseReleased", x + 24, y);
  const moved = await evaluate(read);
  if (fixture === "tpl-spring.html") {
    assert.deepEqual(moved, values, "a horizontal drag must not displace or release the mass");
    await mouse("mousePressed", x, y);
    await mouse("mouseMoved", x, y + 24);
    assert.equal((await evaluate(read)).at(-1), "0");
    await mouse("mouseReleased", x, y + 24);
  } else {
    assert.notDeepEqual(moved, values, "dragging the handle must update the number");
  }
  await evaluate('document.querySelector(".lab-reset").click()');
  assert.deepEqual(await evaluate(read), values);
  if (fixture !== "tpl-lab.html") {
    await evaluate('document.querySelector(".lab-play").click()');
    const dial = await evaluate('(() => {const r=document.querySelector(".lab-dial").getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()');
    await mouse("mousePressed", ...dial);
    assert.equal(await evaluate('Boolean(document.querySelector(".lab").dataset.playing)'), false, "hold must freeze playback");
    await mouse("mouseReleased", ...dial);
  }
  assert.equal(await evaluate('Boolean(document.querySelector(".lab").dataset.dragging)'), false);
}

async function checkTables(fixture, evalExpr) {
  const table = await evalExpr(`(${readTable.toString()})()`);
  if (fixture === "tpl-compare.html") {
    assert.ok(table.aligned, "sorting must keep numeric headings aligned with values");
    assert.deepEqual(table.times, ["−0,05 мс", "2,1 мс", "12,5 мс", "105,0 мс"]);
    assert.deepEqual(table.reversed, table.times.slice().reverse());
    assert.deepEqual(table.counts, ["990", "9 400", "11 200", "18 500"]);
    assert.deepEqual(table.ids, ["1.1", "100x", "10x", "2.0.1"]);
  } else {
    assert.deepEqual(table.times, ["3 ms", "18.5 ms", "1,001.2 ms"]);
  }
}

async function checkPlots(evalExpr) {
  const sequence = await evalExpr(`(async () => {
    const root = document.querySelectorAll(".plot-wrap").item(8);
    const chart = root.querySelector(".plot-svg");
    chart.style.width = "620px";
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
    const days = [...chart.querySelectorAll("text")].filter(t =>
      t.textContent.startsWith("2026-12-") && t.style.visibility !== "hidden"
    ).map(t => Number(t.textContent.slice(8, 10)));
    chart.style.width = "";
    return { days, name: root.querySelector(".step-key").getAttribute("aria-label") };
  })()`);
  assert.ok(sequence.days.length >= 2 && sequence.days.at(-1) === 27);
  assert.equal(new Set(sequence.days.slice(1).map((day, i) => day - sequence.days[i])).size, 1, "timestamp spacing " + sequence.days);
  assert.match(sequence.name, /Latency/);
  const plot = await evalExpr(`(${readPlots.toString()})()`);
  assert.deepEqual([plot.cursor, plot.dependent, plot.end], ["0.175", "175", "1"]);
  assert.deepEqual([plot.sliderStart, plot.sliderNext], ["0,25", "0,375"]);
  assert.equal(plot.explicitPrecision, "1,50");
  assert.deepEqual(plot.partialStep, ["0.9", "1"], "a partial final step must be reversible");
  assert.match(plot.initial, /0,25.*0,375 мс/);
  assert.match(plot.fraction, /0,375.*0,5625 мс.*\+0,1875 мс/);
  assert.match(plot.changedScale, /0,75 мс.*\+0,375 мс/);
  assert.equal(plot.poleX, "0.5");
  assert.match(plot.gap, /нет данных/i);
  assert.match(plot.latest, /Сб.*0,1 мс.*−0,2 мс.*0,3 мс/);
  assert.match(plot.negative, /Пт.*−0,2 мс.*−0,5 мс/);
  assert.match(plot.missing, /Чт.*нет данных/i);
  assert.match(plot.zero, /Ср.*0 мс.*−0,3 мс/);
  assert.match(plot.first, /Пн.*нет данных/i);
  assert.equal(plot.latest, plot.last);
  assert.equal(plot.segments, 2, "a missing observation must break the line");
  assert.ok(plot.matchesAmount, "a standalone delta should use the amount's typeface");
  assert.match(plot.gaps, /нет данных.*Пн.*Чт/i, "explain missing dates before the user moves the cursor");
  assert.equal(plot.unchanged, true, "selections must leave the series path intact");
  assert.equal(plot.shift, 0, "a missing observation must not move the chart under the pointer");
  assert.match(plot.flat, /нет данных/i);
  assert.equal(plot.single, "img");
  assert.equal(plot.badCoords, false);
  assert.ok(plot.labels.includes("999999999,123456") && plot.labels.includes("999999999,123457"), "both y ticks should stay visible");
  assert.ok(plot.labels.includes("До"), "long final label must not suppress the first tick");
  assert.equal(plot.axisWidth, 232, "measure the redrawn axis, not the previous wider layout");
  assert.ok(plot.tickGap >= 8, "wide y ticks must leave room for both x labels at 232px, gap " + plot.tickGap);
  assert.match(plot.hover, /До.*Исходное значение/);
  assert.equal(plot.resized, plot.hover);
  assert.match(plot.next, /последняя подпись.*\+0,000001 п\. п\./);
  assert.match(plot.startGap, /Нет исходного значения/);
}

async function checkRender(filePath, width, evalExpr, errors) {
  const metrics = await evalExpr(`(() => {
    const root = document.getElementById("iui-root");
    const docEl = document.documentElement;
    const overflow = Math.max(0, docEl.scrollWidth - docEl.clientWidth);
    const text = (document.body.innerText || "").trim();
    const hasNaN = /\\bNaN\\b/.test(text);
    return { children: root ? root.children.length : 0, overflow, hasNaN };
  })()`);
  if (errors.length) throw new Error(`${filePath} @${width}px: ${errors.join("\n")}`);
  if (metrics.children < 1) throw new Error(`${filePath} @${width}px: empty #iui-root`);
  if (metrics.overflow > 0) throw new Error(`${filePath} @${width}px: horizontal overflow ${metrics.overflow}px`);
  if (metrics.hasNaN) throw new Error(`${filePath} @${width}px: rendered NaN in body text`);
}

async function checkLargeText() {
  const frame = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  document.documentElement.style.fontSize = "200%";
  await frame();
  const rect = el => el.getBoundingClientRect();
  const box = selector => rect(document.querySelector(selector));
  const bounds = box(".lab-wave");
  const weight = box(".lab-weight");
  const settings = box(".lab-settings");
  const labels = Array.from(document.querySelectorAll(".lab-wave text"), rect).filter(r => r.width);
  const fits = labels.every(r => r.left >= bounds.left - 1 && r.right <= bounds.right + 1
    && r.top >= bounds.top - 1 && r.bottom <= bounds.bottom + 1);
  const clear = settings.bottom <= weight.top || settings.right <= weight.left;
  const separate = labels.every((r, i) => labels.slice(i + 1).every(b => r.bottom <= b.top
    || r.top >= b.bottom || r.left >= b.right || r.right <= b.left));
  document.documentElement.style.fontSize = "";
  await frame();
  return { fits, clear, separate };
}

function readList() {
  const rows = [...document.querySelectorAll(".list-row")];
  if (!rows.length) return null;
  const shown = () => rows.filter(row => row.getBoundingClientRect().width);
  const reading = () => document.querySelector(".list-detail").innerText;
  const back = document.querySelector(".list-back");
  const field = document.querySelector('input[type="search"]');
  const query = value => {
    field.value = value;
    field.dispatchEvent(new Event("input"));
  };
  const key = (node, k) => node.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));
  const initial = shown().length;
  const split = document.querySelector(".list-detail").getBoundingClientRect().width > 0;
  query("рАзМеР");
  const duplicates = shown().length;
  key(field, "ArrowDown");
  key(document.activeElement, "ArrowDown");
  const moved = document.activeElement === rows[2];
  rows[2].click();
  const selected = reading();
  const tied = document.getElementById(rows[2].getAttribute("aria-controls")).offsetWidth > 0;
  const visible = shown().length;
  if (!split) back.click();
  const restored = field.value === "рАзМеР" && document.activeElement === rows[2];
  query("16 px");
  const detailHit = shown()[0] === rows[0] && shown().length === 1;
  query("ни одной такой записи");
  const empty = document.querySelector(".list-empty").offsetWidth > 0 && !shown().length;
  document.querySelector(".search-clear").click();
  const cleared = shown().length === initial && !field.value && document.activeElement === field;
  rows[1].click();
  const second = reading();
  if (!split) key(back, "Escape");
  const escaped = document.activeElement === rows[1];
  query("пусто");
  field.focus();
  const reader = document.querySelector(".reader");
  reader.style.width = "280px";
  const canRecover = field.offsetWidth > 0 && !back.offsetWidth && document.querySelector(".list-empty").offsetWidth > 0;
  const singleFocus = getComputedStyle(field).outlineStyle === "none" && getComputedStyle(field.parentElement).boxShadow !== "none";
  reader.style.width = "";
  document.querySelector(".search-clear").click();
  return { initial, split, duplicates, moved, selected, tied, visible, restored, detailHit, empty, cleared, second, escaped, canRecover, singleFocus };
}

async function checkList(width, evalExpr) {
  const list = await evalExpr("(" + readList.toString() + ")()");
  assert.ok(list, "list layout should render a searchable index");
  assert.equal(list.split, width === 728);
  assert.deepEqual([list.initial, list.duplicates, list.visible], [3, 2, width === 728 ? 2 : 0]);
  assert.ok(list.moved && list.tied && list.detailHit, "keyboard navigation and search should reach the associated document");
  assert.match(list.selected, /Высота от 44 px/);
  assert.match(list.second, /Основной текст 14 px/);
  assert.ok(list.empty && list.cleared, "the empty state needs a working clear action");
  assert.ok(list.canRecover, "shrinking a filtered reader must leave search accessible with no matching detail");
  assert.ok(list.singleFocus, "the focused search field should have one outline around the whole control");
  if (width === 320) assert.ok(list.restored && list.escaped, "Back and Escape should return to the same filtered row");
}

function inspectListDetails() {
  const [outer, nested] = document.querySelectorAll(".reader");
  const rows = [...outer.querySelectorAll(":scope > .reader-grid > .list-index .list-row")];
  const starts = rows.map(row => row.querySelector(".list-label").getBoundingClientRect().left);
  const aligned = Math.max(...starts) - Math.min(...starts) < 1;
  const textOnly = !nested.querySelector(".list-row .line-icon");
  const [field, scroll, back, value, plot] = [".tbl-filter", ".list-scroll", ".list-back", ".txt-mono", ".plot-svg"]
    .map(selector => document.querySelector(selector));
  const filter = text => {
    field.value = text;
    field.dispatchEvent(new Event("input"));
  };
  const key = (node, key) => node.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  const narrow = getComputedStyle(back).display !== "none";
  const stops = () => rows.filter(row => !row.hidden && row.tabIndex === 0);
  const oneStop = stops().length === 1 && stops()[0] === rows[3];
  rows[3].click();
  nested.querySelector("input").focus();
  key(document.activeElement, "Escape");
  const nestedHere = nested.offsetWidth > 0;
  if (narrow) back.click();
  filter("Kind 1");
  scroll.scrollTop = scroll.scrollHeight;
  const start = scroll.scrollTop;
  rows[25].click();
  const linked = value.textContent === "Chart" && plot.getBoundingClientRect().width > 0;
  key(plot, "Home");
  const position = plot.getAttribute("aria-valuenow");
  if (narrow) back.click();
  const same = start > 0 && start === scroll.scrollTop && field.value === "Kind 1";
  const current = stops().length === 1 && stops()[0] === rows[25];
  filter("Entry 2");
  const untouched = value.textContent === "Chart";
  filter("");
  const bounds = scroll.getBoundingClientRect();
  const active = rows[25].getBoundingClientRect();
  const restoredVisible = active.top >= bounds.top - 1 && active.bottom <= bounds.bottom + 1;
  rows[25].click();
  const mounted = plot.isConnected && plot.getAttribute("aria-valuenow") === position;
  document.querySelector(".preset-btn").click();
  const described = back.getAttribute("aria-describedby") === rows[3].id;
  if (narrow) back.click();
  const returned = rows[3].getBoundingClientRect();
  const visible = returned.top >= bounds.top - 1 && returned.bottom <= bounds.bottom + 1;
  const reset = value.textContent === "Three" && rows[3].getAttribute("aria-current") === "true";
  rows[1].click();
  const panel = outer.querySelector(".list-page > .iui-panel");
  const singleHeading = panel.parentElement.querySelectorAll("h2, h3").length === 1;
  const flush = getComputedStyle(panel).boxShadow === "none" && getComputedStyle(panel).paddingLeft === "0px";
  const [a, b] = panel.querySelectorAll(".ctrl");
  const column = a.getBoundingClientRect().bottom < b.getBoundingClientRect().top;
  if (narrow) back.click();
  rows[30].click();
  const series = outer.querySelector(".list-page > .iui-panel > .plot-wrap").parentElement;
  const noInset = getComputedStyle(series).paddingBottom === "0px";
  const fallback = series.parentElement.querySelector(".list-title")?.textContent === "Entry 30";
  return { aligned, textOnly, nestedHere, linked, same, untouched, mounted, reset, oneStop, current,
    restoredVisible, visible, described, singleHeading, flush, column, noInset, fallback };
}

async function checkListDetails(evalExpr) {
  const details = await evalExpr("(" + inspectListDetails.toString() + ")()");
  for (const [key, ok] of Object.entries(details)) assert.equal(ok, true, "list details: " + key);
}

function inspectChoiceGroup(selector) {
  const group = document.querySelector(selector);
  const items = [...group.querySelectorAll('[role="radio"],[role="option"]')];
  const aria = group.getAttribute("role") === "listbox" ? "aria-selected" : "aria-checked";
  const valid = () => items.filter(b => b.tabIndex === 0).length === 1;
  const press = (key, index) => {
    document.activeElement.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
    return document.activeElement === items.at(index) && items.at(index).getAttribute(aria) === "true" && valid();
  };
  items[0].focus();
  return Boolean(group.getAttribute("aria-label")) && valid() &&
    press("End", -1) && press("Home", 0) && press("ArrowDown", 1) && press("ArrowUp", 0) && press("ArrowUp", -1);
}

async function inspectReadingDrawings() {
  const field = document.querySelector(".list-index input");
  const back = document.querySelector(".list-back");
  const rows = [...document.querySelectorAll(".list-row")];
  const heights = [], tops = [], titles = [], restored = [], hints = [], lefts = [], sources = [];
  for (const row of rows) {
    row.click();
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const pane = document.querySelector(".list-page:not([hidden])");
    const title = pane.querySelector(".lab-title, .plot-title");
    titles.push(title.textContent);
    tops.push(title.getBoundingClientRect().top);
    lefts.push(title.getBoundingClientRect().left);
    const source = pane.querySelector(".list-source");
    if (source?.offsetWidth) sources.push(source.textContent);
    heights.push(pane.parentElement.offsetHeight);
    const hint = pane.querySelector(".lab-hint");
    if (hint) hints.push(hint.getBoundingClientRect().bottom);
    if (back.offsetHeight) {
      back.click();
      restored.push(document.activeElement === row);
    }
  }
  field.value = "ВЛОЖЕННЫЕ";
  field.dispatchEvent(new Event("input"));
  const found = rows.filter(row => !row.hidden).map(row => row.textContent);
  return { heights, tops, titles, found, restored, hints, lefts, sources };
}

async function checkReadingDrawings(width, evalExpr, withSources) {
  const result = await evalExpr("(" + inspectReadingDrawings.toString() + ")()");
  assert.deepEqual(result.found, ["Скругления"]);
  assert.deepEqual(result.titles, ["Вложенные радиусы", "Пружина", "Движение панели", "Время ответа"]);
  const span = values => Math.max(...values) - Math.min(...values);
  assert.deepEqual(result.sources, withSources ? ["Модель", "Модель", "Модель", "Пример"] : []);
  assert.ok(span(result.lefts) <= 1, "inconsistent title inset: " + result.lefts);
  assert.ok(span(result.tops) <= 3, "inconsistent title alignment: " + result.tops);
  if (width === 320) {
    assert.deepEqual(result.restored, [true, true, true, true]);
  } else {
    assert.ok(span(result.heights) <= 1, "detail height changed: " + result.heights);
    assert.ok(span(result.hints) <= 1, "inconsistent figure footer: " + result.hints);
  }
}

function inspectStages() {
  const nodes = [...document.querySelectorAll(".node")];
  nodes.at(-1).click();
  return {
    numbers: nodes.map(n => n.querySelector(".node-index")?.textContent || ""),
    icons: document.querySelectorAll(".node .px-icon").length,
    animated: !!document.querySelector(".pixel-canvas"),
    detail: document.querySelector(".txt-note").textContent,
  };
}

async function checkArchitecture(fixture, evalExpr) {
  const stages = await evalExpr("(" + inspectStages.toString() + ")()");
  const expected = fixture === "tpl-stages.html"
    ? { numbers: ["1", "2"], icons: 0, animated: false, detail: "Отправлено" }
    : { numbers: ["", ""], icons: 2, animated: true, detail: "Офлайн сборка" };
  assert.deepEqual(stages, expected);
}

function inspectEstimate() {
  const controls = [...document.querySelectorAll(".trk")];
  const [less, more] = document.querySelectorAll(".ctrl .stepper button");
  if (!less || !more) return null;
  const results = [];
  const widths = [];
  function read() {
    results.push(document.querySelector(".kpi-v")?.textContent.trim());
    for (const stepper of document.querySelectorAll(".ctrl .stepper")) {
      widths.push(stepper.getBoundingClientRect().width);
    }
  }
  read();
  more.click();
  read();
  less.click();
  read();
  for (const [i, key] of [[0, "End"], [1, "End"], [0, "Home"]]) {
    controls[i].dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    read();
  }
  less.click();
  read();
  const aligned = [...document.querySelectorAll(".ctrl")].every(ctrl => {
    const box = cls => ctrl.querySelector(cls).getBoundingClientRect();
    const name = box(".ctrl-name"), value = box(".ctrl-val"), track = box(".trk");
    const steps = box(".stepper");
    return Math.abs(name.left - track.left) < 1 && Math.abs(steps.right - track.right) < 1 &&
      Math.abs((name.top + name.bottom) - (value.top + value.bottom)) < 2;
  });
  return { results, aligned, stable: Math.max(...widths) - Math.min(...widths) < 1, hasChart: !!document.querySelector(".plot-svg") };
}

function inspectWeek() {
  const [prev, next] = document.querySelectorAll(".plot-nav button");
  if (!prev || !next) return null;
  const chart = document.querySelector(".plot-svg");
  const read = () => chart.getAttribute("aria-valuetext").replaceAll(/\s+/g, " ");
  const rect = el => el.getBoundingClientRect();
  const midX = el => (rect(el).left + rect(el).right) / 2;
  const nav = prev.parentElement;
  const offset = Math.abs(midX(nav) - midX(nav.querySelector(".plot-caption")));
  const imbalance = Math.abs((rect(prev).left - rect(nav).left) - (rect(nav).right - rect(next).right));
  const top = rect(chart).top;
  const latest = read();
  const tickOffset = Math.abs(midX(chart.querySelector(".plot-tick")) - midX(chart.querySelector(".plot-mark")));
  next.click();
  const atEnd = read() === latest;
  for (let i = 0; i < 3; i++) prev.click();
  const missing = read();
  const movement = Math.abs(rect(chart).top - top);
  next.click();
  const caption = document.querySelector(".plot-nav .plot-caption").textContent;
  return { atEnd, latest, missing, caption, friday: read(), offset, imbalance, movement, tickOffset };
}

async function checkNavigation(fixture, width, evalExpr) {
  if (fixture === "guide.html") {
    const ticks = await evalExpr(`(async () => {
      document.querySelectorAll(".list-row")[3].click();
      await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
      return [...document.querySelectorAll(".plot-svg text")].filter(t =>
        t.textContent.startsWith("Dec ") && t.style.visibility !== "hidden"
      ).map(t => Number(t.textContent.slice(4)));
    })()`);
    assert.ok(ticks.length >= 2 && ticks.at(-1) === 27);
    const gaps = ticks.slice(1).map((day, i) => day - ticks[i]);
    assert.equal(new Set(gaps).size, 1, "use equal date intervals up to the latest observation " + ticks);
  }
  if (fixture === "simulator.html") {
    const report = await evalExpr("(" + inspectEstimate.toString() + ")()");
    assert.deepEqual(report, {
      results: ["500 MB", "525 MB", "500 MB", "2500 MB", "5000 MB", "0 MB", "0 MB"],
      aligned: true, stable: true, hasChart: false,
    });
  }
  if (fixture === "trend.html") {
    assert.match(await evalExpr(`document.getElementById(document.querySelector(".plot-svg")
      .getAttribute("aria-describedby"))?.textContent || ""`), /No data.*Thu/, "announce the missing day even with an inline label");
    const week = await evalExpr("(" + inspectWeek.toString() + ")()");
    assert.ok(week?.atEnd, "the last date should be visible, with controls that stop at the edge");
    assert.match(week.latest, /Sun.*21\.8 ms.*−16\.65 ms/);
    assert.match(week.missing, /Thu.*No data/);
    assert.equal(week.caption, "Fri");
    assert.match(week.friday, /Fri.*32\.85 ms/);
    assert.ok(week.imbalance < 1 && week.offset < 1, "off-centre date control " + JSON.stringify(week));
    assert.ok(week.movement < 1, "plot shifted while stepping to missing day");
    assert.ok(week.tickOffset < 1, "date must be centred beneath the marker " + week.tickOffset);
  }
  if (fixture === "reading-drawings.html" || fixture === "reading-sources.html") {
    await checkReadingDrawings(width, evalExpr, fixture === "reading-sources.html");
  }
  if (fixture === "tpl-list.html") await checkList(width, evalExpr);
  if (fixture === "list-details.html") await checkListDetails(evalExpr);
  if (fixture === "tpl-stages.html" || fixture === "tpl-architecture.html") await checkArchitecture(fixture, evalExpr);
  if (fixture === "demo.html" || fixture === "extra.html") {
    const role = fixture === "demo.html" ? "listbox" : "radiogroup";
    assert.ok(await evalExpr(`(${inspectChoiceGroup.toString()})('[role=${role}]')`), role + " needs a name, one Tab stop and arrow navigation");
  }
}

async function checkFixture(cdp, sessionId, filePath, width, evalExpr) {
  const fixture = path.basename(filePath);
  assert.equal(await evalExpr('getComputedStyle(document.documentElement).colorScheme'), "dark");
  if (await evalExpr('!!document.querySelector(\'meta[name="theme-color"]\')')) {
    assert.equal(await evalExpr("getComputedStyle(document.body).backgroundColor"), "rgb(10, 11, 10)");
  } else if (width === 320) {
    assert.equal(await evalExpr('getComputedStyle(document.querySelector(".iui-root")).backgroundColor'), "rgb(17, 17, 16)");
  }
  await checkNavigation(fixture, width, evalExpr);
  if (fixture === "drawings.html") await checkDrawings(evalExpr);
  const mouse = (type, x, y) => cdp.send("Input.dispatchMouseEvent", {
    type, x, y, button: "left", buttons: type === "mouseReleased" ? 0 : 1, clickCount: 1,
  }, sessionId);
  await checkGesture(fixture, evalExpr, mouse);
  const setMotion = value => cdp.send("Emulation.setEmulatedMedia", { features: [
    { name: "prefers-reduced-motion", value }, { name: "prefers-color-scheme", value: width === 728 ? "dark" : "light" },
  ] }, sessionId);
  await checkMotion(fixture, width, evalExpr, mouse, setMotion);
  if (width === 320 && fixture === "tpl-spring.html") {
    assert.deepEqual(await evalExpr(`(${checkLargeText.toString()})()`), { fits: true, clear: true, separate: true });
  }
  if (fixture === "tpl-compare.html" || fixture === "tpl-english.html") await checkTables(fixture, evalExpr);
  if (fixture === "plot-readings.html") await checkPlots(evalExpr);
}

async function checkInteraction(filePath, evalExpr) {
  const inter = await evalExpr(`(() => {
    let clicked = 0;
    for (const sel of ['.seg-btn[aria-selected="false"]', '.seg-btn[aria-checked="false"]', '.preset-btn', '.toggle-btn', '.flashcard']) {
      const el = document.querySelector(sel);
      if (el) { el.click(); clicked++; }
    }
    const trk = document.querySelector('.trk');
    if (trk) {
      trk.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
      clicked++;
    }
    const text = (document.body.innerText || "").trim();
    const overflowAfter = Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth);
    return { clicked, hasNaN: /\\bNaN\\b/.test(text), overflowAfter };
  })()`);
  if (inter.hasNaN) throw new Error(`${filePath}: NaN appeared after interaction`);
  if (inter.overflowAfter > 0) throw new Error(`${filePath}: overflow ${inter.overflowAfter}px after interaction`);
}

async function auditFile(cdp, filePath) {
  const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
  const errors = [];
  const externalReqs = [];
  const unsubs = [];

  unsubs.push(cdp.on("Runtime.exceptionThrown", (p, sid) => {
    if (sid !== sessionId) return;
    const desc = p.exceptionDetails?.exception?.description || p.exceptionDetails?.text || "JS exception";
    errors.push(`exception: ${desc}`);
  }));
  unsubs.push(cdp.on("Runtime.consoleAPICalled", (p, sid) => {
    if (sid !== sessionId || p.type !== "error") return;
    errors.push(`console.error: ${(p.args || []).map(a => a.value || a.description).join(" ")}`);
  }));
  unsubs.push(cdp.on("Log.entryAdded", (p, sid) => {
    if (sid !== sessionId || p.entry?.level !== "error") return;
    errors.push(`log.error (${p.entry.source || "browser"}): ${p.entry.text || ""}`);
  }));
  unsubs.push(cdp.on("Network.requestWillBeSent", (p, sid) => {
    if (sid !== sessionId) return;
    const u = p.request?.url || "";
    if (u && !/^(file:|about:|data:|blob:)/i.test(u)) externalReqs.push(u);
  }));

  try {
    await cdp.send("Page.enable", {}, sessionId);
    if (path.basename(filePath) === "clock.html") {
      await cdp.send("Page.addScriptToEvaluateOnNewDocument", { source: `(${controlClock.toString()})()` }, sessionId);
    }
    await cdp.send("Runtime.enable", {}, sessionId);
    await cdp.send("Log.enable", {}, sessionId);
    await cdp.send("Network.enable", {}, sessionId);

    const evalExpr = async expr => {
      const r = await cdp.send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }, sessionId);
      if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || "eval failed");
      return r.result?.value;
    };

    for (const width of [728, 320]) {
      await cdp.send("Emulation.setEmulatedMedia", { features: [
        { name: "prefers-color-scheme", value: width === 728 ? "dark" : "light" },
        { name: "prefers-reduced-motion", value: "no-preference" },
      ] }, sessionId);
      await cdp.send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: width < 500 }, sessionId);
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          offLoad();
          reject(new Error(`page load timeout (${filePath} @${width}px)`));
        }, LOAD_TIMEOUT_MS);
        const offLoad = cdp.on("Page.loadEventFired", (_, sid) => {
          if (sid !== sessionId) return;
          clearTimeout(timer);
          offLoad();
          resolve();
        });
        cdp.send("Page.navigate", { url: pathToFileURL(path.resolve(filePath)).href }, sessionId).catch(err => {
          clearTimeout(timer);
          offLoad();
          reject(err);
        });
      });
      await new Promise(r => setTimeout(r, 120));

      await checkRender(filePath, width, evalExpr, errors);
      await checkFixture(cdp, sessionId, filePath, width, evalExpr);
      if (width === 728) await checkInteraction(filePath, evalExpr);
    }

    if (errors.length) throw new Error(`${filePath}: ${errors.join("; ")}`);
    if (externalReqs.length) throw new Error(`${filePath}: external requests: ${externalReqs.join(", ")}`);
  } finally {
    for (const off of unsubs) off();
    await cdp.send("Target.closeTarget", { targetId }).catch(() => {});
  }
}

async function main() {
  const files = process.argv.slice(2);
  if (!files.length) {
    console.error("usage: browser_smoke.mjs <html-file>...");
    process.exit(2);
  }
  const bin = findChromium();
  if (!bin) {
    if (process.env.CHROME_BIN || process.env.CI === "true") {
      throw new Error("Chrome is required. Set CHROME_BIN to a Chromium or Chrome executable.");
    }
    console.error("browser_smoke: no local Chromium/Chrome binary found (skipping)");
    process.exit(77);
  }
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "inset-cdp-"));
  let proc = null;
  let cdp = null;
  try {
    proc = launchBrowser(bin, tmpDir);
    cdp = await CdpClient.connect(await devToolsEndpoint(proc));
    for (const f of files) await auditFile(cdp, f);
    console.log(`BROWSER_SMOKE_OK (${files.length} file(s))`);
  } finally {
    await stopBrowser(proc, cdp);
    try {
      fs.rmSync(tmpDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    } catch (cleanupErr) {
      console.error(`browser_smoke: warning: failed to remove ${tmpDir}: ${cleanupErr.message}`);
    }
  }
}

main().catch(err => {
  console.error(`browser_smoke: ${err.message}`);
  process.exit(1);
});

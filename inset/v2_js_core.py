"""Pure JS core for Intelligent UI v2 (directly runnable in Node for parity & unit tests)."""

from __future__ import annotations

JS_CORE = """\
const FORBIDDEN_KEYS = new Set([
  "__proto__", "constructor", "prototype", "hasOwnProperty",
  "toString", "valueOf", "__defineGetter__", "__defineSetter__",
  "__lookupGetter__", "__lookupSetter__"
]);
const FP_SCALE = 1000000;
const ARRAY_INDEX_RE = /^(0|[1-9]\\d*)$/;

function normZero(v) {
  return v === 0 ? 0 : v;
}

function hydrateNullProto(val) {
  if (Array.isArray(val)) return val.map(hydrateNullProto);
  if (val && typeof val === "object") {
    const out = Object.create(null);
    for (const k of Object.keys(val)) {
      if (FORBIDDEN_KEYS.has(k)) throw new Error("Forbidden key: " + k);
      out[k] = hydrateNullProto(val[k]);
    }
    return out;
  }
  return val;
}

function decodePtrSegment(seg, ptr) {
  for (let i = 0; i < seg.length; i++) {
    if (seg[i] !== "~") continue;
    const next = seg[i + 1];
    if (next !== "0" && next !== "1") {
      throw new Error("Malformed escape in pointer: " + ptr);
    }
    i++;
  }
  const clean = seg.replace(/~1/g, "/").replace(/~0/g, "~");
  if (FORBIDDEN_KEYS.has(clean)) throw new Error("Forbidden pointer segment: " + clean);
  return clean;
}

function decodePtr(ptr) {
  if (typeof ptr !== "string" || !ptr.startsWith("/") || ptr === "/") {
    throw new Error("Invalid pointer: " + ptr);
  }
  return ptr.slice(1).split("/").map(seg => decodePtrSegment(seg, ptr));
}

function getPtr(obj, ptr) {
  const segs = decodePtr(ptr);
  let cur = obj;
  for (const s of segs) {
    if (cur == null || typeof cur !== "object") return undefined;
    if (Array.isArray(cur) && !ARRAY_INDEX_RE.test(s)) return undefined;
    if (!Object.prototype.hasOwnProperty.call(cur, s)) return undefined;
    cur = cur[s];
  }
  return cur;
}

function arrayIndex(arr, seg) {
  if (!ARRAY_INDEX_RE.test(seg)) throw new Error("Invalid array segment: " + seg);
  const idx = Number(seg);
  if (idx < 0 || idx >= arr.length) throw new Error("Array index out of bounds: " + seg);
  return idx;
}

function setPtr(obj, ptr, val) {
  const segs = decodePtr(ptr);
  let cur = obj;
  for (let i = 0; i < segs.length - 1; i++) {
    const s = segs[i];
    if (Array.isArray(cur)) {
      cur = cur[arrayIndex(cur, s)];
    } else {
      if (cur[s] == null || typeof cur[s] !== "object") {
        cur[s] = Object.create(null);
      }
      cur = cur[s];
    }
  }
  const last = segs[segs.length - 1];
  if (Array.isArray(cur)) {
    cur[arrayIndex(cur, last)] = val;
  } else {
    cur[last] = val;
  }
}

function snapSlider(raw, minV, maxV, stepV) {
  if (!Number.isFinite(raw)) return normZero(minV);
  const minFp = Math.round(minV * FP_SCALE);
  const maxFp = Math.round(maxV * FP_SCALE);
  const stepFp = Math.max(1, Math.round(stepV * FP_SCALE));
  const clamped = Math.max(minV, Math.min(maxV, raw));
  const clampedFp = Math.round(clamped * FP_SCALE);
  const idx = Math.round((clampedFp - minFp) / stepFp);
  const regularFp = Math.min(maxFp, Math.max(minFp, minFp + idx * stepFp));
  if (Math.abs(clampedFp - maxFp) < Math.abs(clampedFp - regularFp)) {
    return normZero(maxFp / FP_SCALE);
  }
  return normZero(regularFp / FP_SCALE);
}

function evalUnary(op, a) {
  switch (op) {
    case "neg": case "-": return normZero(-a);
    case "abs": return Math.abs(a);
    case "floor": return normZero(Math.floor(a));
    case "ceil": return normZero(Math.ceil(a));
    case "round": return normZero(Math.floor(a + 0.5));
    case "sqrt": return a >= 0 ? normZero(Math.sqrt(a)) : NaN;
    case "ln": return a > 0 ? normZero(Math.log(a)) : NaN;
    case "log10": return a > 0 ? normZero(Math.log10(a)) : NaN;
    case "exp": return a > 709 ? NaN : normZero(Math.exp(a));
    default: return NaN;
  }
}

function evalCompare(op, a, b) {
  let ok;
  switch (op) {
    case "==": ok = a === b; break;
    case "!=": ok = a !== b; break;
    case "<": ok = a < b; break;
    case "<=": ok = a <= b; break;
    case ">": ok = a > b; break;
    case ">=": ok = a >= b; break;
    default: return NaN;
  }
  return ok ? 1 : 0;
}

function evalPow(a, b) {
  if (Math.abs(b) > 1000 && Math.abs(a) !== 0 && Math.abs(a) !== 1) return NaN;
  return Math.pow(a, b);
}

function evalBinary(op, a, b) {
  let res = NaN;
  switch (op) {
    case "+": res = a + b; break;
    case "-": res = a - b; break;
    case "*": res = a * b; break;
    case "/": res = b === 0 ? NaN : a / b; break;
    case "%": res = b === 0 ? NaN : a % b; break;
    case "^": res = evalPow(a, b); break;
    case "min": res = Math.min(a, b); break;
    case "max": res = Math.max(a, b); break;
    default: return evalCompare(op, a, b);
  }
  return Number.isFinite(res) ? normZero(res) : NaN;
}

function evalSpecial(op, node, env, depth) {
  if (op === "if") {
    const c = evalAst(node[1], env, depth + 1);
    if (!Number.isFinite(c)) return NaN;
    return evalAst(c !== 0 ? node[2] : node[3], env, depth + 1);
  }
  const v = evalAst(node[1], env, depth + 1);
  const lo = evalAst(node[2], env, depth + 1);
  const hi = evalAst(node[3], env, depth + 1);
  return (Number.isFinite(v) && Number.isFinite(lo) && Number.isFinite(hi))
    ? normZero(Math.min(hi, Math.max(lo, v))) : NaN;
}

function evalAst(node, env, depth = 0) {
  if (depth > 16) return NaN;
  if (typeof node === "number") return normZero(node);
  if (typeof node === "string") {
    if (FORBIDDEN_KEYS.has(node) || !Object.prototype.hasOwnProperty.call(env, node)) return NaN;
    return normZero(Number(env[node]));
  }
  if (!Array.isArray(node) || node.length < 2) return NaN;
  const op = node[0];
  if (op === "if" || op === "clamp") return evalSpecial(op, node, env, depth);
  const a = evalAst(node[1], env, depth + 1);
  if (!Number.isFinite(a)) return NaN;
  if (node.length === 2) return evalUnary(op, a);
  const b = evalAst(node[2], env, depth + 1);
  if (!Number.isFinite(b)) return NaN;
  return evalBinary(op, a, b);
}

function evalVisible(cond, state) {
  if (!cond) return true;
  const v = getPtr(state, cond.path);
  if (Object.prototype.hasOwnProperty.call(cond, "eq")) return v === cond.eq;
  if (Object.prototype.hasOwnProperty.call(cond, "ne")) return v !== cond.ne;
  if (Object.prototype.hasOwnProperty.call(cond, "truthy")) return Boolean(v) === Boolean(cond.truthy);
  if (v !== null && typeof v === "object") return false;
  if (Object.prototype.hasOwnProperty.call(cond, "gt")) return Number(v) > Number(cond.gt);
  if (Object.prototype.hasOwnProperty.call(cond, "gte")) return Number(v) >= Number(cond.gte);
  if (Object.prototype.hasOwnProperty.call(cond, "lt")) return Number(v) < Number(cond.lt);
  if (Object.prototype.hasOwnProperty.call(cond, "lte")) return Number(v) <= Number(cond.lte);
  return true;
}

function rubberband(overshoot, dim, constant = 0.55) {
  const a = Math.abs(overshoot);
  return (a * dim * constant) / (dim + constant * a);
}

function formatPlural(val, forms) {
  if (!Array.isArray(forms) || (forms.length !== 2 && forms.length !== 3)) return "";
  if (!Number.isFinite(val)) return forms[forms.length - 1];
  const isInt = Math.abs(val - Math.round(val)) < 1e-9;
  if (forms.length === 2) {
    return (isInt && Math.abs(Math.round(val)) === 1) ? forms[0] : forms[1];
  }
  if (!isInt) return forms[1];
  const n = Math.abs(Math.round(val));
  const n100 = n % 100;
  const n10 = n % 10;
  if (n100 >= 11 && n100 <= 19) return forms[2];
  if (n10 === 1) return forms[0];
  if (n10 >= 2 && n10 <= 4) return forms[1];
  return forms[2];
}
"""

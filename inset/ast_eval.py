"""Zero-eval infix/prefix AST formula parser, evaluator, DAG solver, and x1e6 grid checker."""

from __future__ import annotations

import itertools
import math
import re
from typing import Any

from .errors import IuiError

MAX_FORMULA_CHARS = 512
MAX_FORMULA_TOKENS = 128
MAX_AST_DEPTH = 12
MAX_AST_NODES = 64
MAX_DERIVED_FORMULAS = 64
MAX_GRID_POINTS = 4096
FP_SCALE = 1_000_000
MAX_SLIDER_ABS = 1e9
MIN_SLIDER_STEP = 1e-6

UNARY_OPS = frozenset({"neg", "sqrt", "floor", "ceil", "round", "abs", "ln", "log10", "exp"})
BINARY_OPS = frozenset({"+", "-", "*", "/", "%", "^", "min", "max", "==", "!=", "<", "<=", ">", ">="})
TERNARY_OPS = frozenset({"clamp", "if"})
FUNC_ARITY: dict[str, int] = {
    "sqrt": 1,
    "floor": 1,
    "ceil": 1,
    "round": 1,
    "abs": 1,
    "ln": 1,
    "log10": 1,
    "exp": 1,
    "min": 2,
    "max": 2,
    "clamp": 3,
    "if": 3,
}
ALL_OPS = UNARY_OPS | BINARY_OPS | TERNARY_OPS

_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(?P<num>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"|(?P<op>==|!=|<=|>=|[+\-*/%^(),<>])"
    r"|(?P<id>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<bad>\S)"
    r")"
)
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_FORBIDDEN_VARS = frozenset({
    "__proto__", "constructor", "prototype", "hasOwnProperty",
    "toString", "valueOf", "__defineGetter__", "__defineSetter__",
    "__lookupGetter__", "__lookupSetter__",
})


def is_real_number(val: Any) -> bool:
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        return False
    try:
        return math.isfinite(float(val))
    except OverflowError:
        return False


def _norm_zero(val: float) -> float:
    return 0.0 if val == 0.0 else val


def _tokenize(expr: str, path: str) -> list[tuple[str, str]]:
    if len(expr) > MAX_FORMULA_CHARS:
        raise IuiError(
            "FORMULA_LIMIT_EXCEEDED",
            path,
            f"Formula exceeds {MAX_FORMULA_CHARS} chars",
            "Shorten formula or split into derived formulas.",
        )
    tokens: list[tuple[str, str]] = []
    for m in _TOKEN_RE.finditer(expr):
        kind = m.lastgroup
        if kind == "bad" or kind is None:
            raise IuiError(
                "FORMULA_SYNTAX_ERROR",
                path,
                f"Disallowed token in formula: {m.group(0)!r}",
                "Use numeric literals, variable names, and whitelisted math operators.",
            )
        tokens.append((kind, m.group(kind)))
        if len(tokens) > MAX_FORMULA_TOKENS:
            raise IuiError(
                "FORMULA_LIMIT_EXCEEDED",
                path,
                f"Formula exceeds {MAX_FORMULA_TOKENS} tokens",
                "Simplify formula or split into derived formulas.",
            )
    if not tokens:
        raise IuiError("FORMULA_SYNTAX_ERROR", path, "Empty formula", "Provide a math expression.")
    return tokens


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]], path: str) -> None:
        self.tokens = tokens
        self.pos = 0
        self.path = path
        self.nodes = 0

    def _peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _eat(self, expected: str | None = None) -> tuple[str, str]:
        tok = self._peek()
        if tok is None or (expected is not None and tok[1] != expected):
            raise IuiError(
                "FORMULA_SYNTAX_ERROR",
                self.path,
                f"Unexpected token {tok[1] if tok else 'EOF'!r}",
                f"Expected {expected!r}." if expected else "Check formula syntax.",
            )
        self.pos += 1
        return tok

    def _bump_node(self, depth: int) -> None:
        self.nodes += 1
        if depth > MAX_AST_DEPTH or self.nodes > MAX_AST_NODES:
            raise IuiError(
                "FORMULA_LIMIT_EXCEEDED",
                self.path,
                f"Formula exceeds AST bounds (depth <= {MAX_AST_DEPTH}, nodes <= {MAX_AST_NODES})",
                "Flatten expression or extract sub-expressions into 'derived'.",
            )

    def parse(self) -> Any:
        node = self._cmp(1)
        if self._peek() is not None:
            raise IuiError(
                "FORMULA_SYNTAX_ERROR",
                self.path,
                f"Unexpected trailing token {self._peek()[1]!r}",
                "Check missing operators or unmatched parentheses.",
            )
        return node

    def _cmp(self, depth: int) -> Any:
        left = self._add(depth)
        tok = self._peek()
        if tok and tok[0] == "op" and tok[1] in ("==", "!=", "<", "<=", ">", ">="):
            op = self._eat()[1]
            self._bump_node(depth)
            right = self._add(depth + 1)
            return [op, left, right]
        return left

    def _add(self, depth: int) -> Any:
        node = self._mul(depth)
        while (tok := self._peek()) and tok[0] == "op" and tok[1] in ("+", "-"):
            op = self._eat()[1]
            self._bump_node(depth)
            node = [op, node, self._mul(depth + 1)]
        return node

    def _mul(self, depth: int) -> Any:
        node = self._unary(depth)
        while (tok := self._peek()) and tok[0] == "op" and tok[1] in ("*", "/", "%"):
            op = self._eat()[1]
            self._bump_node(depth)
            node = [op, node, self._unary(depth + 1)]
        return node

    def _unary(self, depth: int) -> Any:
        tok = self._peek()
        if tok and tok[0] == "op" and tok[1] == "-":
            self._eat("-")
            self._bump_node(depth)
            return ["neg", self._unary(depth + 1)]
        if tok and tok[0] == "op" and tok[1] == "+":
            self._eat("+")
            return self._unary(depth + 1)
        return self._power(depth)

    def _power(self, depth: int) -> Any:
        base = self._primary(depth)
        tok = self._peek()
        if tok and tok[0] == "op" and tok[1] == "^":
            self._eat("^")
            self._bump_node(depth)
            return ["^", base, self._unary(depth + 1)]
        return base

    def _primary(self, depth: int) -> Any:
        self._bump_node(depth)
        tok = self._peek()
        if tok is None:
            raise IuiError("FORMULA_SYNTAX_ERROR", self.path, "Unexpected end of formula", "Complete expression.")
        kind, val = tok
        if kind == "num":
            self._eat()
            num = float(val)
            if not math.isfinite(num):
                raise IuiError("FORMULA_DOMAIN_ERROR", self.path, f"Non-finite literal {val}", "Use finite numbers.")
            return _norm_zero(num)
        if kind == "op" and val == "(":
            self._eat("(")
            inner = self._cmp(depth + 1)
            self._eat(")")
            return inner
        if kind == "id":
            return self._ident_or_call(depth)
        raise IuiError("FORMULA_SYNTAX_ERROR", self.path, f"Unexpected token {val!r}", "Check expression syntax.")

    def _ident_or_call(self, depth: int) -> Any:
        name = self._eat()[1]
        if name in _FORBIDDEN_VARS:
            raise IuiError("FORBIDDEN_KEY", self.path, f"Forbidden variable name: {name}", "Rename variable.")
        if (nxt := self._peek()) and nxt[1] == "(":
            return self._call(name, depth)
        return name

    def _call(self, name: str, depth: int) -> Any:
        if name not in FUNC_ARITY:
            raise IuiError(
                "FORMULA_SYNTAX_ERROR",
                self.path,
                f"Unknown function: {name}",
                f"Allowed functions: {', '.join(sorted(FUNC_ARITY))}.",
            )
        self._eat("(")
        args = [self._cmp(depth + 1)]
        while (nxt := self._peek()) and nxt[1] == ",":
            self._eat(",")
            args.append(self._cmp(depth + 1))
        self._eat(")")
        expected = FUNC_ARITY[name]
        if len(args) != expected:
            raise IuiError(
                "FORMULA_SYNTAX_ERROR",
                self.path,
                f"Function {name}() expects {expected} arg(s), got {len(args)}",
                f"Pass exactly {expected} argument(s) to {name}().",
            )
        return [name, *args]


def _validate_ast_node(node: Any, path: str, depth: int, counter: list[int]) -> Any:
    counter[0] += 1
    if depth > MAX_AST_DEPTH or counter[0] > MAX_AST_NODES:
        raise IuiError(
            "FORMULA_LIMIT_EXCEEDED",
            path,
            f"AST exceeds bounds (depth <= {MAX_AST_DEPTH}, nodes <= {MAX_AST_NODES})",
            "Simplify expression.",
        )
    if is_real_number(node):
        return _norm_zero(float(node))
    if isinstance(node, str):
        if not _IDENT_RE.match(node) or node in _FORBIDDEN_VARS:
            raise IuiError("FORMULA_SYNTAX_ERROR", path, f"Invalid variable identifier: {node!r}", "Use [A-Za-z_][A-Za-z0-9_]*.")
        return node
    if not isinstance(node, list) or len(node) < 2 or not isinstance(node[0], str):
        raise IuiError("FORMULA_SYNTAX_ERROR", path, "Invalid prefix AST node", "Use [op, arg1, ...].")
    return _validate_ast_op(node, path, depth, counter)


def _validate_ast_op(node: list[Any], path: str, depth: int, counter: list[int]) -> list[Any]:
    op = node[0]
    if op == "-" and len(node) == 2:
        return ["neg", _validate_ast_node(node[1], path, depth + 1, counter)]
    if op not in ALL_OPS:
        raise IuiError(
            "FORMULA_BLOCKED_OP",
            path,
            f"Blocked AST operator: {op!r}",
            f"Allowed ops: {', '.join(sorted(ALL_OPS))}.",
        )
    arity = 1 if op in UNARY_OPS else 2 if op in BINARY_OPS else 3
    if len(node) - 1 != arity:
        raise IuiError(
            "FORMULA_SYNTAX_ERROR",
            path,
            f"Operator {op!r} requires {arity} operand(s), got {len(node) - 1}",
            "Check AST arity.",
        )
    return [op, *(_validate_ast_node(ch, path, depth + 1, counter) for ch in node[1:])]


def compile_formula(raw: Any, path: str = "$.formula") -> Any:
    """Compile an infix string or prefix AST list into a validated normalized prefix AST."""
    if isinstance(raw, str):
        ast = _Parser(_tokenize(raw, path), path).parse()
    elif isinstance(raw, list) or is_real_number(raw):
        ast = raw
    else:
        raise IuiError("FORMULA_SYNTAX_ERROR", path, "Formula must be a string, number, or prefix AST list", "Pass a formula string or prefix array.")
    return _validate_ast_node(ast, path, 1, [0])


def collect_vars(ast: Any, out: set[str] | None = None) -> set[str]:
    acc = out if out is not None else set()
    if isinstance(ast, str):
        acc.add(ast)
    elif isinstance(ast, list):
        for ch in ast[1:]:
            collect_vars(ch, acc)
    return acc


_UNARY_DISPATCH: dict[str, Any] = {
    "neg": lambda a: _norm_zero(-a),
    "abs": abs,
    "floor": lambda a: _norm_zero(float(math.floor(a))),
    "ceil": lambda a: _norm_zero(float(math.ceil(a))),
    "round": lambda a: _norm_zero(float(math.floor(a + 0.5))),
    "sqrt": lambda a: math.sqrt(a) if a >= 0.0 else math.nan,
    "ln": lambda a: math.log(a) if a > 0.0 else math.nan,
    "log10": lambda a: math.log10(a) if a > 0.0 else math.nan,
    "exp": lambda a: math.nan if a > 709.0 else _norm_zero(math.exp(a)),
}


def _eval_unary(op: str, a: float) -> float:
    if not math.isfinite(a):
        return math.nan
    fn = _UNARY_DISPATCH.get(op)
    return fn(a) if fn is not None else math.nan


def _eval_pow(a: float, b: float) -> float:
    if abs(b) > 1000.0 and abs(a) not in (0.0, 1.0):
        return math.nan
    try:
        res = math.pow(a, b)
    except (ValueError, OverflowError):
        return math.nan
    return _norm_zero(res) if math.isfinite(res) else math.nan


def _eval_binary(op: str, a: float, b: float) -> float:
    if not (math.isfinite(a) and math.isfinite(b)):
        return math.nan
    if op == "+":
        res = a + b
    elif op == "-":
        res = a - b
    elif op == "*":
        res = a * b
    elif op == "/":
        res = math.nan if b == 0.0 else a / b
    elif op == "%":
        res = math.nan if b == 0.0 else math.fmod(a, b)
    elif op == "^":
        return _eval_pow(a, b)
    elif op == "min":
        res = min(a, b)
    elif op == "max":
        res = max(a, b)
    else:
        return _eval_cmp(op, a, b)
    return _norm_zero(res) if math.isfinite(res) else math.nan


def _eval_cmp(op: str, a: float, b: float) -> float:
    if op == "==":
        return 1.0 if a == b else 0.0
    if op == "!=":
        return 1.0 if a != b else 0.0
    if op == "<":
        return 1.0 if a < b else 0.0
    if op == "<=":
        return 1.0 if a <= b else 0.0
    if op == ">":
        return 1.0 if a > b else 0.0
    return 1.0 if a >= b else 0.0


def eval_ast(node: Any, env: dict[str, float]) -> float:
    """Evaluate a validated prefix AST against a numeric environment (parity with JS)."""
    if isinstance(node, (int, float)):
        return _norm_zero(float(node))
    if isinstance(node, str):
        return _norm_zero(float(env[node]))
    op = node[0]
    if op == "if":
        cond = eval_ast(node[1], env)
        if not math.isfinite(cond):
            return math.nan
        return eval_ast(node[2] if cond != 0.0 else node[3], env)
    if op == "clamp":
        v, lo, hi = eval_ast(node[1], env), eval_ast(node[2], env), eval_ast(node[3], env)
        if not (math.isfinite(v) and math.isfinite(lo) and math.isfinite(hi)):
            return math.nan
        return _norm_zero(min(hi, max(lo, v)))
    if op in UNARY_OPS:
        return _eval_unary(op, eval_ast(node[1], env))
    return _eval_binary(op, eval_ast(node[1], env), eval_ast(node[2], env))


def compile_derived_dag(
    derived_raw: Any,
    state_vars: set[str],
    path: str = "$.derived",
) -> tuple[list[tuple[str, Any]], dict[str, set[str]]]:
    """Compile and topologically sort derived formulas with cycle detection."""
    if derived_raw is None:
        return [], {}
    if not isinstance(derived_raw, dict):
        raise IuiError("INVALID_SPEC", path, "'derived' must be an object", "Map derived names to formula strings.")
    if len(derived_raw) > MAX_DERIVED_FORMULAS:
        raise IuiError("LIMIT_EXCEEDED", path, f"Too many derived formulas (max {MAX_DERIVED_FORMULAS})", "Reduce derived count.")

    compiled: dict[str, Any] = {}
    deps: dict[str, set[str]] = {}
    for name, expr in derived_raw.items():
        if not isinstance(name, str) or not _IDENT_RE.match(name) or name in _FORBIDDEN_VARS:
            raise IuiError("FORBIDDEN_KEY", f"{path}.{name}", f"Invalid derived formula name: {name!r}", "Use [A-Za-z_][A-Za-z0-9_]*.")
        if name in state_vars:
            raise IuiError("INVALID_SPEC", f"{path}.{name}", f"Derived name collides with state key {name!r}", "Choose a unique name.")
        ast = compile_formula(expr, f"{path}.{name}")
        compiled[name] = ast
        deps[name] = collect_vars(ast)

    known = state_vars | set(compiled)
    for name, ref_vars in deps.items():
        unknown = sorted(ref_vars - known)
        if unknown:
            raise IuiError(
                "FORMULA_UNKNOWN_VAR",
                f"{path}.{name}",
                f"Unknown variable(s) in derived formula: {', '.join(unknown)}",
                "Declare referenced variables in 'state' or 'derived'.",
            )

    order = _topo_sort(compiled, deps, path)
    base_deps = _resolve_base_deps(order, deps, state_vars)
    return [(k, compiled[k]) for k in order], base_deps


def _topo_sort(compiled: dict[str, Any], deps: dict[str, set[str]], path: str) -> list[str]:
    state_mark: dict[str, int] = {}
    order: list[str] = []

    def visit(name: str) -> None:
        mark = state_mark.get(name, 0)
        if mark == 2:
            return
        if mark == 1:
            raise IuiError("FORMULA_CYCLE", f"{path}.{name}", f"Circular dependency in derived formula {name!r}", "Break the cycle.")
        state_mark[name] = 1
        for dep in sorted(deps[name]):
            if dep in compiled:
                visit(dep)
        state_mark[name] = 2
        order.append(name)

    for key in compiled:
        visit(key)
    return order


def _resolve_base_deps(order: list[str], deps: dict[str, set[str]], state_vars: set[str]) -> dict[str, set[str]]:
    resolved: dict[str, set[str]] = {}
    for name in order:
        acc: set[str] = set()
        for dep in deps[name]:
            if dep in state_vars:
                acc.add(dep)
            elif dep in resolved:
                acc.update(resolved[dep])
        resolved[name] = acc
    return resolved


def eval_with_derived(ast: Any, base_env: dict[str, float], derived_order: list[tuple[str, Any]]) -> float:
    env = dict(base_env)
    for name, d_ast in derived_order:
        env[name] = eval_ast(d_ast, env)
    return eval_ast(ast, env)


def slider_grid_values(min_v: float, max_v: float, step_v: float, path: str) -> list[float]:
    """Build exact x1e6 fixed-point slider values with O(1) cardinality guard."""
    if not (is_real_number(min_v) and is_real_number(max_v) and is_real_number(step_v)):
        raise IuiError("INVALID_PROP", path, "Slider min/max/step must be finite numbers", "Use finite numeric bounds.")
    if min_v >= max_v or step_v < MIN_SLIDER_STEP:
        raise IuiError("INVALID_PROP", path, "Slider requires min < max and step >= 1e-6", "Fix slider bounds/step.")
    if abs(min_v) > MAX_SLIDER_ABS or abs(max_v) > MAX_SLIDER_ABS:
        raise IuiError("INVALID_PROP", path, f"Slider bounds must stay within ±{int(MAX_SLIDER_ABS)}", "Narrow slider range.")

    min_fp = round(min_v * FP_SCALE)
    max_fp = round(max_v * FP_SCALE)
    step_fp = round(step_v * FP_SCALE)
    if (
        min_fp >= max_fp
        or step_fp <= 0
        or abs(min_fp / FP_SCALE - min_v) > 1e-9
        or abs(max_fp / FP_SCALE - max_v) > 1e-9
        or abs(step_fp / FP_SCALE - step_v) > 1e-9
    ):
        raise IuiError("INVALID_PROP", path, "Slider min/max/step must be representable at 1e-6 precision", "Use bounds/step with at most 6 decimal places.")

    count = (max_fp - min_fp) // step_fp + 1
    has_tail = (max_fp - min_fp) % step_fp != 0
    total_pts = count + (1 if has_tail else 0)
    if total_pts > MAX_GRID_POINTS:
        raise IuiError(
            "FORMULA_GRID_LIMIT",
            path,
            f"Slider has {total_pts} steps (limit {MAX_GRID_POINTS})",
            "Increase step size or narrow slider range.",
        )
    vals = [_norm_zero((min_fp + i * step_fp) / FP_SCALE) for i in range(count)]
    if has_tail:
        vals.append(_norm_zero(max_fp / FP_SCALE))
    return vals


def _active_formula_sliders(
    ast: Any,
    path: str,
    derived_base_deps: dict[str, set[str]],
    slider_grids: dict[str, list[float]],
) -> list[str]:
    dep_vars: set[str] = set()
    for v in collect_vars(ast):
        dep_vars.update(derived_base_deps.get(v, {v}))
    active = sorted(v for v in dep_vars if v in slider_grids)
    product_size = 1
    for sv in active:
        product_size *= len(slider_grids[sv])
        if product_size > MAX_GRID_POINTS:
            raise IuiError(
                "FORMULA_GRID_LIMIT",
                path,
                f"Slider Cartesian grid exceeds {MAX_GRID_POINTS} points for formula",
                "Increase slider steps or decouple sliders.",
            )
    return active


def prevalidate_formula_grid(
    ast: Any,
    path: str,
    base_state: dict[str, float],
    derived_order: list[tuple[str, Any]],
    derived_base_deps: dict[str, set[str]],
    slider_grids: dict[str, list[float]],
    extra_envs: list[dict[str, float]],
) -> None:
    """Pre-validate a formula over its dependent slider Cartesian grid across all base/preset states."""
    active_sliders = _active_formula_sliders(ast, path, derived_base_deps, slider_grids)
    dep_non_slider = _dep_non_slider_vars(ast, derived_base_deps, slider_grids)
    distinct_bases = _distinct_base_envs(base_state, extra_envs, dep_non_slider)

    for env in extra_envs:
        if not math.isfinite(eval_with_derived(ast, env, derived_order)):
            raise IuiError(
                "FORMULA_DOMAIN_ERROR",
                path,
                "Formula produced non-finite value on initial/preset state",
                "Guard division by zero, negative roots, or overflow.",
            )
    if not active_sliders:
        return
    axes = [slider_grids[sv] for sv in active_sliders]
    grid_len = math.prod(len(a) for a in axes)
    if grid_len * len(distinct_bases) > MAX_GRID_POINTS:
        raise IuiError(
            "FORMULA_GRID_LIMIT",
            path,
            f"Combined preset x slider grid exceeds {MAX_GRID_POINTS} points",
            "Reduce slider steps or preset combinations.",
        )
    for base in distinct_bases:
        for combo in itertools.product(*axes):
            env = dict(base)
            for sv, sv_val in zip(active_sliders, combo):
                env[sv] = sv_val
            if not math.isfinite(eval_with_derived(ast, env, derived_order)):
                pt = ", ".join(f"{k}={v}" for k, v in zip(active_sliders, combo))
                raise IuiError(
                    "FORMULA_DOMAIN_ERROR",
                    path,
                    f"Formula produced non-finite value at ({pt})",
                    "Guard domain poles (e.g. divide-by-zero) across slider bounds.",
                )


def _dep_non_slider_vars(
    ast: Any,
    derived_base_deps: dict[str, set[str]],
    slider_grids: dict[str, list[float]],
) -> list[str]:
    dep_vars: set[str] = set()
    for v in collect_vars(ast):
        dep_vars.update(derived_base_deps.get(v, {v}))
    return sorted(v for v in dep_vars if v not in slider_grids)


def _distinct_base_envs(
    base_state: dict[str, float],
    extra_envs: list[dict[str, float]],
    keys: list[str],
) -> list[dict[str, float]]:
    seen: set[tuple[float | None, ...]] = set()
    out: list[dict[str, float]] = []
    for env in [base_state, *extra_envs]:
        sig = tuple(env.get(k) for k in keys)
        if sig not in seen:
            seen.add(sig)
            out.append(env)
    return out

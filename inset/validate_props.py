"""Per-component prop validation for Intelligent UI v2 (closed whitelists & bounds)."""

from __future__ import annotations

import itertools
import math
from typing import Any

from .ast_eval import (
    FP_SCALE,
    MAX_GRID_POINTS,
    MAX_SLIDER_ABS,
    collect_vars,
    compile_formula,
    eval_with_derived,
    is_real_number,
    prevalidate_formula_grid,
)
from .catalog import CANVAS_PRESETS, CATALOG, TONES
from .errors import IuiError
from .figures import prepare_figure
from .icons import resolve_icon_bitmap

MAX_TABLE_ROWS = 500
MAX_PIXEL_CELLS = 4096
MAX_PLOT_SAMPLES = 256
CURSOR_STEPS = 200
MAX_FOCUS_STOPS = 32

PROVENANCE_KINDS = frozenset({"fact", "estimate", "sim"})
TAB_LAYOUTS = frozenset({"tabs", "list"})
STACK_DIRS = frozenset({"vertical", "horizontal"})
GAPS = frozenset({"sm", "md", "lg"})
ALIGNS = frozenset({"start", "center", "end", "between"})
TEXT_VARIANTS = frozenset({"title", "subtitle", "note", "mono", "caption"})
ICON_SIZES = frozenset({"sm", "md", "lg"})
SEG_VARIANTS = frozenset({"pill", "preset"})
GRID_MODES = frozenset({"saturation", "bitmap"})
TABLE_ALIGNS = frozenset({"left", "right"})
DISPLAY_FIELDS = frozenset({
    "label", "value", "unit", "text", "title", "caption", "prefix", "suffix", "bracket", "provenance",
    "peakLabel", "onLabel", "offLabel", "copiedLabel", "front", "back", "badge", "hint", "tag", "id",
})


def check_scalar(value: Any, path: str) -> None:
    # Objects in the offline document have a null prototype. They cannot be
    # coerced to strings or numbers by the DOM.
    if isinstance(value, (dict, list)):
        raise IuiError("INVALID_PROP", path, "Expected a scalar value", "Use text, a number, a boolean or null.")


def check_display_fields(obj: dict[str, Any], path: str) -> None:
    for key, value in obj.items():
        if key in DISPLAY_FIELDS:
            check_scalar(value, f"{path}.{key}")


def _check_scalar_list(values: Any, path: str, *, allow_rows: bool = False) -> None:
    if values is None:
        return
    if not isinstance(values, list):
        raise IuiError("INVALID_PROP", path, "Expected a list", "Supply an array of values.")
    for i, value in enumerate(values):
        if allow_rows and isinstance(value, list):
            _check_scalar_list(value, f"{path}[{i}]")
        else:
            check_scalar(value, f"{path}[{i}]")


def check_allowed_props(el_type: str, props: dict[str, Any], path: str) -> None:
    allowed = CATALOG[el_type].allowed_props
    check_display_fields(props, path)
    for k in props:
        if k.startswith("_"):
            raise IuiError("INVALID_PROP", f"{path}.{k}", f"Internal prop key {k!r} is forbidden in input", "Remove keys starting with '_'.")
        if k not in allowed:
            raise IuiError(
                "INVALID_PROP",
                f"{path}.{k}",
                f"Unknown prop {k!r} for {el_type}",
                f"Allowed props: {', '.join(sorted(allowed)) or '(none)'}.",
            )


def _check_enum(p: dict[str, Any], key: str, allowed: frozenset[str], path: str) -> None:
    if key in p and p[key] is not None:
        val = p[key]
        if not isinstance(val, str) or val not in allowed:
            raise IuiError("INVALID_PROP", f"{path}.{key}", f"Invalid {key}: {val!r}", f"Use one of: {', '.join(sorted(allowed))}.")


def _check_bind(val: Any, path: str, forbidden: frozenset[str], required: bool = True) -> None:
    if val is None and not required:
        return
    if not isinstance(val, str) or not val:
        raise IuiError("INVALID_PROP", path, f"Invalid state bind key: {val!r}", "Use a valid state key string.")
    if val in forbidden:
        raise IuiError("FORBIDDEN_KEY", path, f"Forbidden state bind key: {val!r}", "Rename state key.")


def _compile_and_check(raw: Any, path: str, ctx: dict[str, Any]) -> Any:
    ast = compile_formula(raw, path)
    unknown = sorted(collect_vars(ast) - ctx["known_vars"])
    if unknown:
        raise IuiError("FORMULA_UNKNOWN_VAR", path, f"Unknown variable(s): {', '.join(unknown)}", "Declare variables in 'state' or 'derived'.")
    ctx["formula_vars"].update(collect_vars(ast))
    prevalidate_formula_grid(
        ast, path, ctx["numeric_state"], ctx["derived_order"], ctx["derived_deps"], ctx["slider_grids"], ctx["extra_envs"]
    )
    return ast


def _v_topbar(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_enum(p, "provenanceKind", PROVENANCE_KINDS, path)


def _v_stack(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_enum(p, "direction", STACK_DIRS, path)
    _check_enum(p, "surface", frozenset({"panel"}), path)
    _check_enum(p, "gap", GAPS, path)
    _check_enum(p, "align", ALIGNS, path)
    if "wrap" in p and not isinstance(p["wrap"], bool):
        raise IuiError("INVALID_PROP", f"{path}.wrap", "Stack 'wrap' must be boolean", "Use true or false.")


def _v_grid(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_enum(p, "gap", GAPS, path)
    if "columns" in p and p["columns"] is not None:
        c = p["columns"]
        if not isinstance(c, int) or isinstance(c, bool) or not (1 <= c <= 4):
            raise IuiError("INVALID_PROP", f"{path}.columns", "Grid 'columns' must be int 1..4", "Pick 1, 2, 3, or 4.")


def _check_nonempty_str(val: Any, path: str, msg: str, hint: str) -> None:
    if not isinstance(val, str) or not val.strip():
        raise IuiError("INVALID_PROP", path, msg, hint)


def _v_tabs(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_bind(p.get("bind"), f"{path}.bind", ctx["forbidden"], required=False)
    _check_enum(p, "layout", TAB_LAYOUTS, path)
    is_list = p.get("layout") == "list"
    tabs = p.get("tabs")
    if not isinstance(tabs, list) or not tabs:
        raise IuiError("INVALID_PROP", f"{path}.tabs", "Tabs requires non-empty 'tabs' list", "Add at least one tab.")
    seen: set[str] = set()
    for idx, tab in enumerate(tabs):
        tpath = f"{path}.tabs[{idx}]"
        tid = tab.get("id") if isinstance(tab, dict) else None
        if not isinstance(tid, str) or not tid or tid in seen:
            raise IuiError("INVALID_PROP", f"{tpath}.id", f"Tab requires unique non-empty string id: {tid!r}", "Set unique string 'id'.")
        seen.add(tid)
        check_display_fields(tab, tpath)
        _check_enum(tab, "provenanceKind", PROVENANCE_KINDS, tpath)
        if is_list:
            _check_nonempty_str(tab.get("label"), f"{tpath}.label", "List tab requires non-empty string 'label'", "Set non-empty string 'label'.")
            for key in ("provenance", "bracket"):
                if key in tab:
                    _check_nonempty_str(tab[key], f"{tpath}.{key}", f"List tab '{key}' must be a non-empty string", f"Pass a non-empty string for '{key}'.")
        for key in ("summary", "group"):
            if key in tab:
                _check_nonempty_str(tab[key], f"{tpath}.{key}", f"Tab '{key}' must be a non-empty string", f"Pass a non-empty string for '{key}'.")


def _check_unit_forms(p: dict[str, Any], path: str) -> None:
    if "unitForms" not in p or p["unitForms"] is None:
        return
    forms = p["unitForms"]
    if not isinstance(forms, list) or len(forms) not in (2, 3) or not all(isinstance(f, str) and bool(f.strip()) and len(f) <= 32 for f in forms):
        raise IuiError("INVALID_PROP", f"{path}.unitForms", "unitForms must be list of 2 (EN) or 3 (RU) non-empty strings", "Pass [one, other] or [one, few, many].")


def _v_slider_extra(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_unit_forms(p, path)
    if "keyStep" in p and p["keyStep"] is not None:
        ks = p["keyStep"]
        if not is_real_number(ks) or float(ks) <= 0:
            raise IuiError("INVALID_PROP", f"{path}.keyStep", "Slider 'keyStep' must be positive finite number", "Use a positive number.")
    if "precision" in p and p["precision"] is not None:
        pr = p["precision"]
        if not isinstance(pr, int) or isinstance(pr, bool) or not (0 <= pr <= 6):
            raise IuiError("INVALID_PROP", f"{path}.precision", "Slider 'precision' must be int 0..6", "Use 0..6.")


def _v_segmented(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_bind(p.get("bind"), f"{path}.bind", ctx["forbidden"])
    _check_enum(p, "variant", SEG_VARIANTS, path)
    opts = p.get("options")
    if not isinstance(opts, list) or not opts or not all(isinstance(o, dict) and "value" in o for o in opts):
        raise IuiError("INVALID_PROP", f"{path}.options", "SegmentedControl requires non-empty list of { value, label }", "Fix options list.")
    for idx, opt in enumerate(opts):
        check_display_fields(opt, f"{path}.options[{idx}]")


def _v_toggle(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_bind(p.get("bind"), f"{path}.bind", ctx["forbidden"])


def _v_copy(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    if "stateKeys" in p and p["stateKeys"] is not None:
        sk = p["stateKeys"]
        if not isinstance(sk, list) or not all(isinstance(k, str) and k not in ctx["forbidden"] for k in sk):
            raise IuiError("INVALID_PROP", f"{path}.stateKeys", "CopyButton 'stateKeys' must list valid state keys", "Pass string state keys.")


def _v_formula_value(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_unit_forms(p, path)
    p["_ast"] = _compile_and_check(p.get("formula"), f"{path}.formula", ctx)


def _v_metric(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_unit_forms(p, path)
    if p.get("formula") is not None:
        p["_ast"] = _compile_and_check(p["formula"], f"{path}.formula", ctx)
    if p.get("accentWhen") is not None:
        p["_accentAst"] = _compile_and_check(p["accentWhen"], f"{path}.accentWhen", ctx)


def _v_badge(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_enum(p, "tone", TONES, path)


def _v_text(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_enum(p, "variant", TEXT_VARIANTS, path)
    _check_bind(p.get("bind"), f"{path}.bind", ctx["forbidden"], required=False)
    if "stateMap" in p and p["stateMap"] is not None and not isinstance(p["stateMap"], dict):
        raise IuiError("INVALID_PROP", f"{path}.stateMap", "Text 'stateMap' must be an object", "Map state values to strings.")
    for key, value in (p.get("stateMap") or {}).items():
        check_scalar(value, f"{path}.stateMap.{key}")


def _v_matrix(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    rows = p.get("rows", [])
    if not isinstance(rows, list) or len(rows) > 32:
        raise IuiError("LIMIT_EXCEEDED", f"{path}.rows", "Matrix accepts up to 32 rows", "Limit matrix rows.")
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise IuiError("INVALID_PROP", f"{path}.rows[{idx}]", "Each Matrix row must be an object", "Use { label, value|formula }.")
        check_display_fields(row, f"{path}.rows[{idx}]")
        if row.get("formula") is not None:
            row["_ast"] = _compile_and_check(row["formula"], f"{path}.rows[{idx}].formula", ctx)
        elif row.get("value") is not None and not is_real_number(row["value"]):
            raise IuiError("INVALID_PROP", f"{path}.rows[{idx}].value", "Matrix row value must be finite number", "Use 0..10.")


def _v_table_row(row: Any, ridx: int, path: str, ctx: dict[str, Any]) -> None:
    cells = row.get("cells") if isinstance(row, dict) else row
    if not isinstance(cells, list):
        raise IuiError("INVALID_PROP", f"{path}.rows[{ridx}]", "Table row must be a list or { cells }", "Fix row shape.")
    row_path = f"{path}.rows[{ridx}]" + (".cells" if isinstance(row, dict) else "")
    for cidx, cell in enumerate(cells):
        cell_path = f"{row_path}[{cidx}]"
        if not isinstance(cell, dict):
            check_scalar(cell, cell_path)
            continue
        if "formula" not in cell or set(cell) - {"formula", "precision", "unit"}:
            raise IuiError("INVALID_PROP", cell_path, "Invalid table cell", "Use a scalar or { formula, precision?, unit? }.")
        check_display_fields(cell, cell_path)
        cell["_ast"] = _compile_and_check(cell["formula"], f"{cell_path}.formula", ctx)


def _v_table(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    cols = p.get("columns")
    rows = p.get("rows", [])
    if not isinstance(cols, list) or not cols:
        raise IuiError("INVALID_PROP", f"{path}.columns", "Table requires non-empty 'columns'", "Provide column names.")
    _check_scalar_list(cols, f"{path}.columns")
    _check_scalar_list(p.get("total"), f"{path}.total")
    align = p.get("align")
    if align is not None and (not isinstance(align, list) or not all(isinstance(a, str) and a in TABLE_ALIGNS for a in align)):
        raise IuiError("INVALID_PROP", f"{path}.align", "Table 'align' must contain 'left' or 'right'", "Fix align values.")
    if not isinstance(rows, list) or len(rows) > MAX_TABLE_ROWS:
        raise IuiError("LIMIT_EXCEEDED", f"{path}.rows", f"Table rows must be list of <= {MAX_TABLE_ROWS}", "Paginate rows.")
    for ridx, row in enumerate(rows):
        _v_table_row(row, ridx, path, ctx)


def _v_diff(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    for side in ("before", "after"):
        val = p.get(side)
        if not isinstance(val, dict) or not isinstance(val.get("lines", []), list):
            raise IuiError("INVALID_PROP", f"{path}.{side}", f"Diff '{side}' must be object with 'lines' list", "Provide { tag, lines }.")
        check_display_fields(val, f"{path}.{side}")
        _check_scalar_list(val.get("lines"), f"{path}.{side}.lines")


def _v_blueprint(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    if "figure" in p or "params" in p or "title" in p:
        prepare_figure(p, path)
        return
    steps = p.get("steps")
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        raise IuiError("INVALID_PROP", f"{path}.steps", "Blueprint 'steps' must be list of objects", "Provide [{ label, bars? }].")
    for idx, step in enumerate(steps):
        check_display_fields(step, f"{path}.steps[{idx}]")
        _check_scalar_list(step.get("bars"), f"{path}.steps[{idx}].bars")
    _check_scalar_list(p.get("formulas"), f"{path}.formulas")


def _validate_observations(p: dict[str, Any], path: str) -> None:
    for key in p:
        if key not in {"values", "labels", "yUnit", "title"}:
            raise IuiError("INVALID_PROP", f"{path}.{key}", f"Plot '{key}' conflicts with 'values'", "Choose observations or a formula.")
    values = p["values"]
    if not isinstance(values, list) or not values or all(v is None for v in values):
        raise IuiError("INVALID_PROP", f"{path}.values", "Plot needs at least one observation", "Use numbers and null for gaps.")
    if len(values) > MAX_PLOT_SAMPLES:
        raise IuiError("LIMIT_EXCEEDED", f"{path}.values", f"Plot accepts up to {MAX_PLOT_SAMPLES} observations", "Shorten the series.")
    for i, v in enumerate(values):
        if v is None:
            continue
        # A round trip through the slider grid must preserve the observation.
        if not is_real_number(v) or abs(v) > MAX_SLIDER_ABS or round(v * FP_SCALE) / FP_SCALE != v:
            raise IuiError(
                "INVALID_PROP", f"{path}.values[{i}]", "Invalid observation",
                "Use null or a number within ±1e9 with at most six decimal places.",
            )
    if "labels" in p:
        labels = p["labels"]
        if not isinstance(labels, list) or len(labels) != len(values) or not all(isinstance(s, str) and s.strip() for s in labels):
            raise IuiError("INVALID_PROP", f"{path}.labels", "Plot labels must match values", "Supply one non-empty string per slot, including gaps.")


def _v_plot(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    for key in ("title", "xUnit", "yUnit"):
        if key in p and p[key] is not None and not isinstance(p[key], str):
            raise IuiError("INVALID_PROP", f"{path}.{key}", f"Plot '{key}' must be text", "Provide a string.")
    if "values" in p:
        _validate_observations(p, path)
        return
    if "labels" in p:
        raise IuiError("INVALID_PROP", f"{path}.labels", "Plot labels require values", "Remove labels or supply observations.")
    _validate_plot_formula(p, path, ctx)


def collect_plot_cursor(
    p: dict[str, Any], path: str, numeric_state: dict[str, float],
    grids: dict[str, list[float]], slider_keys: set[str],
) -> None:
    """Include cursor writes in the same bounded domain as all other numeric controls."""
    bind = p.get("bindX")
    if bind is None or "values" in p:
        return
    if not isinstance(bind, str) or not bind or bind not in numeric_state:
        raise IuiError("INVALID_PROP", f"{path}.bindX", "Plot bindX must reference a numeric state key", "Declare numeric initial state.")
    if bind in slider_keys:
        return
    lo, hi = p.get("xMin"), p.get("xMax")
    if not is_real_number(lo) or not is_real_number(hi) or not float(lo) < float(hi):
        raise IuiError("INVALID_PROP", path, "Invalid cursor range", "Provide finite xMin < xMax.")
    lo, hi = float(lo), float(hi)
    if not math.isfinite(hi - lo):
        raise IuiError("INVALID_PROP", path, "Cursor range is too large", "Reduce the range of the x axis.")
    # Divide each keyboard step into ten pointer positions. The browser uses
    # the same interpolation, including the endpoints, for dependent readouts.
    p["_cursorSteps"] = CURSOR_STEPS
    values = [lo + (i / CURSOR_STEPS) * (hi - lo) for i in range(CURSOR_STEPS)] + [hi]
    grids[bind] = sorted(set(grids.get(bind, ())).union(values))


def _validate_plot_formula(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    x_var = p.get("xVar")
    if not isinstance(x_var, str) or not x_var or x_var in ctx["forbidden"]:
        raise IuiError("INVALID_PROP", f"{path}.xVar", "Plot requires valid 'xVar' name", "Set xVar.")
    if x_var in ctx["derived_names"]:
        raise IuiError("INVALID_PROP", f"{path}.xVar", f"Plot xVar {x_var!r} cannot collide with a derived formula", "Use a state/axis variable.")
    for k in ("xMin", "xMax", "yMin", "yMax"):
        if not is_real_number(p.get(k)):
            raise IuiError("INVALID_PROP", f"{path}.{k}", f"Plot '{k}' must be finite number", "Provide numeric axis bounds.")
    if float(p["xMin"]) >= float(p["xMax"]) or float(p["yMin"]) >= float(p["yMax"]):
        raise IuiError("INVALID_PROP", path, "Plot requires xMin < xMax and yMin < yMax", "Fix axis bounds.")
    samples = p.get("samples", 48)
    if not isinstance(samples, int) or isinstance(samples, bool) or not (2 <= samples <= MAX_PLOT_SAMPLES):
        raise IuiError("INVALID_PROP", f"{path}.samples", f"Plot 'samples' must be int in 2..{MAX_PLOT_SAMPLES}", "Pick 2..256.")

    ast = compile_formula(p.get("formula"), f"{path}.formula")
    unknown = sorted(collect_vars(ast) - (ctx["known_vars"] | {x_var}))
    if unknown:
        raise IuiError("FORMULA_UNKNOWN_VAR", f"{path}.formula", f"Unknown plot var(s): {', '.join(unknown)}", "Declare vars in state/derived.")
    ctx["formula_vars"].update(collect_vars(ast) - {x_var})
    _check_plot_over_sliders(ast, p, x_var, samples, path, ctx)
    p["_ast"] = ast


def _plot_base_envs(ast: Any, x_var: str, samples: int, path: str, ctx: dict[str, Any]) -> list[dict[str, float]]:
    dep_vars: set[str] = set()
    for v in collect_vars(ast):
        if v != x_var:
            dep_vars.update(ctx["derived_deps"].get(v, {v}))
    sliders = sorted(v for v in dep_vars if v in ctx["slider_grids"] and v != x_var)
    bases = list(ctx["extra_envs"])
    if not sliders:
        return bases
    axes = [ctx["slider_grids"][sv] for sv in sliders]
    if math.prod(len(a) for a in axes) * (samples + 1) > MAX_GRID_POINTS * 4:
        raise IuiError("FORMULA_GRID_LIMIT", f"{path}.formula", "Plot x slider verification exceeds grid limit", "Reduce slider steps or samples.")
    for combo in itertools.product(*axes):
        env = dict(ctx["numeric_state"])
        for sv, sv_val in zip(sliders, combo):
            env[sv] = sv_val
        bases.append(env)
    return bases


def _check_plot_over_sliders(ast: Any, p: dict[str, Any], x_var: str, samples: int, path: str, ctx: dict[str, Any]) -> None:
    x_min, x_max = float(p["xMin"]), float(p["xMax"])
    allow_disc = bool(p.get("allowDiscontinuity", True))
    for base in _plot_base_envs(ast, x_var, samples, path, ctx):
        finite = 0
        for i in range(samples + 1):
            env = dict(base)
            env[x_var] = x_min + (i / samples) * (x_max - x_min)
            if math.isfinite(eval_with_derived(ast, env, ctx["derived_order"])):
                finite += 1
            elif not allow_disc:
                raise IuiError("FORMULA_DOMAIN_ERROR", f"{path}.formula", "Plot formula non-finite with allowDiscontinuity=false", "Enable allowDiscontinuity or guard formula.")
        if finite < 2:
            raise IuiError("FORMULA_DOMAIN_ERROR", f"{path}.formula", f"Plot produced fewer than 2 finite points ({finite})", "Check formula domain over [xMin, xMax].")


def _v_pixel_icon(p: dict[str, Any], path: str, _ctx: dict[str, Any]) -> None:
    _check_enum(p, "size", ICON_SIZES, path)
    p["_bitmap"] = resolve_icon_bitmap(p.get("icon"), p.get("bitmap"), path)


def _v_pixel_nodes(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_bind(p.get("bind"), f"{path}.bind", ctx["forbidden"])
    nodes = p.get("nodes")
    if not isinstance(nodes, list) or not (1 <= len(nodes) <= 12):
        raise IuiError("INVALID_PROP", f"{path}.nodes", "PixelNodes requires 1..12 nodes", "Provide nodes list.")
    seen: set[str] = set()
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or not node["id"].strip():
            raise IuiError("INVALID_PROP", f"{path}.nodes[{idx}]", "Each node requires non-empty string 'id'", "Add node id.")
        if node["id"] in seen:
            raise IuiError("INVALID_PROP", f"{path}.nodes[{idx}].id", f"Duplicate node id: {node['id']!r}", "Use unique node ids.")
        seen.add(node["id"])
        check_display_fields(node, f"{path}.nodes[{idx}]")
        if any(k.startswith("_") for k in node):
            raise IuiError("INVALID_PROP", f"{path}.nodes[{idx}]", "Internal '_' key forbidden in node", "Remove '_' keys.")
        if "icon" in node or "bitmap" in node:
            node["_bitmap"] = resolve_icon_bitmap(node.get("icon"), node.get("bitmap"), f"{path}.nodes[{idx}]")


def _v_pixel_grid(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_enum(p, "mode", GRID_MODES, path)
    _check_scalar_list(p.get("cells"), f"{path}.cells", allow_rows=True)
    cols, rows = p.get("cols"), p.get("rows")
    if not (isinstance(cols, int) and not isinstance(cols, bool) and isinstance(rows, int) and not isinstance(rows, bool)):
        raise IuiError("INVALID_PROP", path, "PixelGrid requires integer 'cols' and 'rows'", "Provide positive ints.")
    if cols < 1 or rows < 1 or cols * rows > MAX_PIXEL_CELLS:
        raise IuiError("LIMIT_EXCEEDED", path, f"PixelGrid cols*rows must be in 1..{MAX_PIXEL_CELLS}", "Reduce grid dimensions.")
    if p.get("valueFormula") is not None:
        p["_valueAst"] = _compile_and_check(p["valueFormula"], f"{path}.valueFormula", ctx)
    if p.get("peakFormula") is not None:
        p["_peakAst"] = _compile_and_check(p["peakFormula"], f"{path}.peakFormula", ctx)


def _v_pixel_canvas(p: dict[str, Any], path: str, ctx: dict[str, Any]) -> None:
    _check_enum(p, "preset", CANVAS_PRESETS, path)
    _check_bind(p.get("focusBind"), f"{path}.focusBind", ctx["forbidden"], required=False)
    if "focusMap" in p and p["focusMap"] is not None:
        fm = p["focusMap"]
        if not isinstance(fm, dict) or len(fm) > MAX_FOCUS_STOPS or not all(is_real_number(v) for v in fm.values()):
            raise IuiError("INVALID_PROP", f"{path}.focusMap", f"focusMap must map <= {MAX_FOCUS_STOPS} keys to finite numbers", "Keep focusMap bounded.")
    w, h = p.get("width", 216), p.get("height", 12)
    if not (isinstance(w, int) and not isinstance(w, bool) and isinstance(h, int) and not isinstance(h, bool)):
        raise IuiError("INVALID_PROP", path, "PixelCanvas width/height must be integers", "Use positive ints.")
    if w < 8 or h < 4 or w * h > MAX_PIXEL_CELLS:
        raise IuiError("LIMIT_EXCEEDED", path, f"PixelCanvas width*height must stay within {MAX_PIXEL_CELLS}", "Keep canvas <= 4096 pixels.")
    if p.get("rateFormula") is not None:
        p["_rateAst"] = _compile_and_check(p["rateFormula"], f"{path}.rateFormula", ctx)


PROP_VALIDATORS: dict[str, Any] = {
    "Topbar": _v_topbar,
    "Stack": _v_stack,
    "Grid": _v_grid,
    "Tabs": _v_tabs,
    "Slider": _v_slider_extra,
    "SegmentedControl": _v_segmented,
    "Toggle": _v_toggle,
    "CopyButton": _v_copy,
    "Metric": _v_metric,
    "FormulaValue": _v_formula_value,
    "Badge": _v_badge,
    "Text": _v_text,
    "Matrix": _v_matrix,
    "Table": _v_table,
    "Diff": _v_diff,
    "Blueprint": _v_blueprint,
    "Plot": _v_plot,
    "PixelIcon": _v_pixel_icon,
    "PixelNodes": _v_pixel_nodes,
    "PixelGrid": _v_pixel_grid,
    "PixelCanvas": _v_pixel_canvas,
}

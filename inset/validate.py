"""Strict validation for Intelligent UI v1 and v2 specifications."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from .ast_eval import compile_derived_dag, is_real_number, slider_grid_values
from .catalog import (
    CATALOG,
    ELEMENT_TOP_KEYS,
    RESERVED_TOP_KEYS,
    V1_KINDS,
    V2_ROOT_KEYS,
)
from .errors import IuiError
from .validate_props import (
    PROP_VALIDATORS,
    check_allowed_props,
    check_display_fields,
    check_scalar,
    collect_plot_cursor,
)

MAX_ELEMENTS = 200
MAX_TREE_DEPTH = 16
MAX_STATE_KEYS = 128
MAX_POINTER_INDEX = 10_000

ELEMENT_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
FORBIDDEN_KEYS = frozenset({
    "__proto__",
    "constructor",
    "prototype",
    "hasOwnProperty",
    "toString",
    "valueOf",
    "__defineGetter__",
    "__defineSetter__",
    "__lookupGetter__",
    "__lookupSetter__",
})
VISIBLE_OPS = frozenset({"eq", "ne", "gt", "gte", "lt", "lte", "truthy"})
ALLOWED_ACTIONS = frozenset({"setState", "toggleState", "applyPreset", "copyText"})


def _check_forbidden_recursive(obj: Any, path: str) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str) or k in FORBIDDEN_KEYS:
                raise IuiError("FORBIDDEN_KEY", f"{path}.{k}", f"Forbidden key: {k!r}", "Rename key.")
            _check_forbidden_recursive(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_forbidden_recursive(item, f"{path}[{idx}]")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool) and not is_real_number(obj):
        raise IuiError("INVALID_SPEC", path, "Non-finite or out-of-range number not allowed", "Use finite IEEE-754 numbers.")


def validate_pointer(ptr: Any, path: str, state: dict[str, Any] | None = None) -> list[str]:
    """Validate RFC 6901 JSON Pointer (rejects empty root, bad ~ escapes, forbidden keys, array mutations)."""
    if not isinstance(ptr, str) or not ptr.startswith("/") or ptr == "/":
        raise IuiError("INVALID_POINTER", path, f"Invalid JSON pointer: {ptr!r}", "Use non-empty '/segment' pointers.")
    decoded: list[str] = []
    for seg in ptr[1:].split("/"):
        _check_pointer_escapes(seg, path)
        clean = seg.replace("~1", "/").replace("~0", "~")
        if clean in FORBIDDEN_KEYS:
            raise IuiError("FORBIDDEN_KEY", path, f"Forbidden pointer segment: {clean!r}", "Avoid prototype keys.")
        if clean.isascii() and clean.isdigit():
            digits = clean.lstrip("0") or "0"
            if len(digits) > len(str(MAX_POINTER_INDEX)) or int(digits) > MAX_POINTER_INDEX:
                raise IuiError("INVALID_POINTER", path, "Array index too large in pointer", f"Keep index <= {MAX_POINTER_INDEX}.")
        decoded.append(clean)
    if state is not None:
        _pointer_value(decoded, state, path)
    return decoded


def _check_no_internal_keys_recursive(obj: Any, path: str) -> None:
    """Reject any '_'-prefixed dict key inside input elements before compiler writes _ast/_bitmap."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k.startswith("_"):
                raise IuiError("INVALID_PROP", f"{path}.{k}", f"Internal key {k!r} is forbidden in input", "Remove keys starting with '_'.")
            _check_no_internal_keys_recursive(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_no_internal_keys_recursive(item, f"{path}[{idx}]")


def _pointer_value(segs: list[str], state: dict[str, Any], path: str) -> Any:
    cur: Any = state
    for seg in segs:
        if isinstance(cur, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", seg) or int(seg) >= len(cur):
                raise IuiError("INVALID_POINTER", path, f"Invalid array index {seg!r} in pointer", "Index arrays with valid integer indices.")
            cur = cur[int(seg)]
        elif isinstance(cur, dict):
            if seg not in cur:
                return None
            cur = cur[seg]
        else:
            raise IuiError("INVALID_POINTER", path, f"Cannot traverse through non-container at segment {seg!r}", "Target an existing object or top-level key.")
    return cur


def _check_pointer_escapes(seg: str, path: str) -> None:
    i = 0
    n = len(seg)
    while i < n:
        if seg[i] == "~":
            if i + 1 >= n or seg[i + 1] not in ("0", "1"):
                raise IuiError("INVALID_POINTER", path, f"Malformed '~' escape in pointer segment {seg!r}", "Use ~0 or ~1.")
            i += 2
        else:
            i += 1


def _check_list_of_dicts(val: Any, path: str) -> list[dict[str, Any]] | None:
    if val is None:
        return None
    if not isinstance(val, list):
        raise IuiError("INVALID_SPEC", path, "Expected a list of objects", "Fix view structure.")
    for idx, item in enumerate(val):
        if not isinstance(item, dict):
            raise IuiError("INVALID_SPEC", f"{path}[{idx}]", "Expected an object", "Fix view structure.")
    return val


def _check_v1_list(val: Any, path: str, msg: str) -> list[Any] | None:
    if val is None:
        return None
    if not isinstance(val, list):
        raise IuiError("INVALID_SPEC", path, msg, "Fix view structure.")
    return val


def _check_v1_scalar(val: Any, path: str, *, allow_none: bool = True) -> None:
    if val is None and not allow_none:
        raise IuiError("INVALID_SPEC", path, "Expected a string or number", "Remove null or provide a scalar value.")
    if val is not None and isinstance(val, (dict, list, bool)):
        raise IuiError("INVALID_SPEC", path, "Expected a string or number", "Provide a scalar value.")


def _check_v1_str(val: Any, path: str, *, allow_none: bool = True) -> None:
    if val is None and not allow_none:
        raise IuiError("INVALID_SPEC", path, "Expected a string", "Provide text.")
    if val is not None and not isinstance(val, str):
        raise IuiError("INVALID_SPEC", path, "Expected a string", "Provide text.")


def _check_v1_row(row: Any, path: str) -> None:
    if not isinstance(row, list):
        raise IuiError("INVALID_SPEC", path, "Expected a list of cell values", "Fix table row.")
    for cidx, cell in enumerate(row):
        if isinstance(cell, (dict, list)):
            raise IuiError("INVALID_SPEC", f"{path}[{cidx}]", "Table cell must be a scalar value", "Use text, numbers, booleans, or null.")


def _validate_v1_item(item: dict[str, Any], ipath: str) -> None:
    for key in ("id", "key", "accent", "title", "subtitle", "note"):
        _check_v1_scalar(item.get(key), f"{ipath}.{key}")
    metrics = _check_list_of_dicts(item.get("metrics"), f"{ipath}.metrics")
    if metrics is None:
        return
    for midx, metric in enumerate(metrics):
        mpath = f"{ipath}.metrics[{midx}]"
        _check_v1_str(metric.get("label"), f"{mpath}.label")
        val = metric.get("value")
        if val is not None and not is_real_number(val):
            raise IuiError("INVALID_SPEC", f"{mpath}.value", "Metric 'value' must be a finite number", "Use a numeric value.")


def _validate_v1_scenario(sc: dict[str, Any], spath: str) -> None:
    for key in ("id", "label", "primary"):
        _check_v1_scalar(sc.get(key), f"{spath}.{key}")
    secondary = _check_v1_list(sc.get("secondary"), f"{spath}.secondary", "'secondary' must be a list")
    if secondary is None:
        return
    for idx, val in enumerate(secondary):
        _check_v1_scalar(val, f"{spath}.secondary[{idx}]", allow_none=False)


def _validate_v1_interactive(view: dict[str, Any], vpath: str) -> None:
    items = _check_list_of_dicts(view.get("items"), f"{vpath}.items")
    if items is not None:
        for idx, item in enumerate(items):
            _validate_v1_item(item, f"{vpath}.items[{idx}]")
    scenarios = _check_list_of_dicts(view.get("scenarios"), f"{vpath}.scenarios")
    if scenarios is not None:
        for idx, sc in enumerate(scenarios):
            _validate_v1_scenario(sc, f"{vpath}.scenarios[{idx}]")


def _validate_v1_diff(view: dict[str, Any], vpath: str) -> None:
    for side in ("before", "after"):
        s = view.get(side)
        if s is None:
            continue
        spath = f"{vpath}.{side}"
        if not isinstance(s, dict):
            raise IuiError("INVALID_SPEC", spath, f"'{side}' must be an object with list 'lines'", "Fix diff structure.")
        for key in ("tag", "caption"):
            _check_v1_scalar(s.get(key), f"{spath}.{key}")
        lines = _check_v1_list(s.get("lines"), f"{spath}.lines", "'lines' must be a list")
        if lines is not None:
            for idx, line in enumerate(lines):
                _check_v1_str(line, f"{spath}.lines[{idx}]", allow_none=False)


def _validate_v1_table(view: dict[str, Any], vpath: str) -> None:
    cols = _check_v1_list(view.get("columns"), f"{vpath}.columns", "'columns' must be a list")
    if cols is not None:
        for idx, col in enumerate(cols):
            _check_v1_scalar(col, f"{vpath}.columns[{idx}]")
    align = _check_v1_list(view.get("align"), f"{vpath}.align", "'align' must be a list")
    if align is not None:
        for idx, val in enumerate(align):
            if not isinstance(val, str) or val not in ("left", "right"):
                raise IuiError("INVALID_SPEC", f"{vpath}.align[{idx}]", "Table alignment must be 'left' or 'right'", "Use 'left' or 'right'.")
    rows = _check_v1_list(view.get("rows"), f"{vpath}.rows", "'rows' must be a list of lists")
    if rows is not None:
        for ridx, row in enumerate(rows):
            _check_v1_row(row, f"{vpath}.rows[{ridx}]")
    total = _check_v1_list(view.get("total"), f"{vpath}.total", "'total' must be a list")
    if total is not None:
        _check_v1_row(total, f"{vpath}.total")


def _validate_v1_blueprint(view: dict[str, Any], vpath: str) -> None:
    steps = _check_list_of_dicts(view.get("steps"), f"{vpath}.steps")
    if steps is not None:
        for idx, step in enumerate(steps):
            spath = f"{vpath}.steps[{idx}]"
            _check_v1_scalar(step.get("label"), f"{spath}.label")
            bars = _check_v1_list(step.get("bars"), f"{spath}.bars", "'bars' must be a list")
            if bars is not None:
                for bidx, bar in enumerate(bars):
                    _check_v1_scalar(bar, f"{spath}.bars[{bidx}]")
    formulas = _check_v1_list(view.get("formulas"), f"{vpath}.formulas", "'formulas' must be a list")
    if formulas is not None:
        for idx, formula in enumerate(formulas):
            _check_v1_str(formula, f"{vpath}.formulas[{idx}]", allow_none=False)


def _validate_v1_shape(view: dict[str, Any], kind: str, vpath: str) -> None:
    if kind == "interactive":
        _validate_v1_interactive(view, vpath)
    elif kind == "diff":
        _validate_v1_diff(view, vpath)
    elif kind == "table":
        _validate_v1_table(view, vpath)
    elif kind == "blueprint":
        _validate_v1_blueprint(view, vpath)


def _validate_v1(spec: dict[str, Any]) -> dict[str, Any]:
    for key in ("title", "hint", "footer", "footer_meta"):
        _check_v1_scalar(spec.get(key), f"$.{key}")
    views = spec.get("views")
    if not isinstance(views, list) or not views:
        raise IuiError("INVALID_SPEC", "$.views", "Spec must contain a non-empty 'views' list", "Add at least one view.")
    seen_ids: set[str] = set()
    norm_views: list[dict[str, Any]] = []
    for idx, view in enumerate(views):
        vpath = f"$.views[{idx}]"
        if not isinstance(view, dict):
            raise IuiError("INVALID_SPEC", vpath, "Each view must be an object", "Provide a JSON object per view.")
        for key in ("label", "bracket", "hint"):
            _check_v1_scalar(view.get(key), f"{vpath}.{key}")
        vid = _validate_v1_view_id(view, idx, seen_ids, vpath)
        kind = _validate_v1_kind(view, vpath)
        _validate_v1_shape(view, kind, vpath)
        norm_views.append({**view, "id": vid, "kind": kind})
    return {**spec, "version": 1, "views": norm_views}


def _validate_v1_view_id(view: dict[str, Any], idx: int, seen: set[str], vpath: str) -> str:
    raw_id = view.get("id")
    _check_v1_scalar(raw_id, f"{vpath}.id")
    vid = f"v{idx}" if raw_id is None else str(raw_id)
    if not vid or vid in FORBIDDEN_KEYS:
        raise IuiError("FORBIDDEN_KEY", f"{vpath}.id", f"Forbidden or empty view id: {vid!r}", "Choose a safe view id.")
    if vid in seen:
        raise IuiError("DUPLICATE_VIEW_ID", f"{vpath}.id", f"Duplicate view id: {vid!r}", "Make every view id unique.")
    seen.add(vid)
    return vid


def _validate_v1_kind(view: dict[str, Any], vpath: str) -> str:
    if "kind" not in view or view["kind"] is None:
        return "blueprint"
    kind = view["kind"]
    if not isinstance(kind, str) or kind not in V1_KINDS:
        allowed = ", ".join(sorted(V1_KINDS))
        raise IuiError("UNKNOWN_KIND", f"{vpath}.kind", f"Unknown view kind: {kind!r}", f"Use one of: {allowed}.")
    return kind


def _validate_visible(vis: Any, path: str, state: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(vis, dict):
        raise IuiError("INVALID_CONDITION", path, "'visible' must be an object", "Use { path: '/key', eq: value }.")
    segments = validate_pointer(vis.get("path"), f"{path}.path")
    current = _pointer_value(segments, state, f"{path}.path")
    ops = [k for k in vis if k != "path"]
    if len(ops) != 1 or ops[0] not in VISIBLE_OPS:
        raise IuiError("INVALID_CONDITION", path, f"Invalid visible condition keys: {ops}", f"Provide 'path' and one of: {', '.join(sorted(VISIBLE_OPS))}.")
    if ops[0] in ("gt", "gte", "lt", "lte"):
        check_scalar(current, f"{path}.path")
        check_scalar(vis[ops[0]], f"{path}.{ops[0]}")
    return vis


def _validate_on(on_map: Any, path: str, state: dict[str, Any], extra_patches: list[tuple[str, dict[str, Any]]], non_num_targets: set[str]) -> None:
    if not isinstance(on_map, dict):
        raise IuiError("INVALID_ACTION", path, "'on' must map events to action objects", "Use { click: { action: ... } }.")
    for ev, act in on_map.items():
        if ev != "click" or not isinstance(act, dict):
            raise IuiError("INVALID_ACTION", f"{path}.{ev}", f"Unsupported event or action at {ev!r}", "Use 'click' with an action object.")
        name = act.get("action")
        if not isinstance(name, str) or name not in ALLOWED_ACTIONS:
            raise IuiError("INVALID_ACTION", f"{path}.{ev}.action", f"Disallowed action: {name!r}", f"Allowed: {', '.join(sorted(ALLOWED_ACTIONS))}.")
        _validate_action_payload(name, act, f"{path}.{ev}", state, extra_patches, non_num_targets)


def _validate_bind_or_path_action(
    name: str,
    act: dict[str, Any],
    path: str,
    state: dict[str, Any],
    extra_patches: list[tuple[str, dict[str, Any]]],
    non_num_targets: set[str],
) -> None:
    has_bind, has_path = "bind" in act, "path" in act
    if has_bind == has_path:
        raise IuiError("INVALID_ACTION", path, f"{name} requires exactly one of 'bind' or 'path'", "Pass either 'bind' or 'path'.")
    if has_bind:
        key = act["bind"]
        if not isinstance(key, str) or not key:
            raise IuiError("INVALID_ACTION", f"{path}.bind", f"Invalid action bind: {key!r}", "Use a valid state key string.")
        if key in FORBIDDEN_KEYS:
            raise IuiError("FORBIDDEN_KEY", f"{path}.bind", f"Forbidden action bind: {key!r}", "Use a safe state key.")
        if name == "setState":
            extra_patches.append((path, {key: act.get("value")}))
        else:
            non_num_targets.add(key)
        return
    segs = validate_pointer(act["path"], f"{path}.path", state)
    if len(segs) == 1 and name == "setState":
        extra_patches.append((path, {segs[0]: act.get("value")}))
    else:
        non_num_targets.add(segs[0])


def _validate_action_payload(
    name: str,
    act: dict[str, Any],
    path: str,
    state: dict[str, Any],
    extra_patches: list[tuple[str, dict[str, Any]]],
    non_num_targets: set[str],
) -> None:
    if name in ("setState", "toggleState"):
        _validate_bind_or_path_action(name, act, path, state, extra_patches, non_num_targets)
    elif name == "copyText":
        check_scalar(act.get("text"), f"{path}.text")
    elif name == "applyPreset":
        vals = act.get("values")
        if not isinstance(vals, dict):
            raise IuiError("INVALID_ACTION", f"{path}.values", "applyPreset requires 'values' dict", "Pass key/value state updates.")
        extra_patches.append((f"{path}.values", vals))


def _child_ids_of(el: dict[str, Any], el_path: str) -> list[str]:
    refs: list[str] = []
    el_type = el["type"]
    children = el.get("children")
    if children is not None:
        if not CATALOG[el_type].allows_children:
            raise IuiError("INVALID_PROP", f"{el_path}.children", f"{el_type} does not accept children", "Move children into Stack/Grid/Stage.")
        if not isinstance(children, list) or not all(isinstance(c, str) for c in children):
            raise IuiError("INVALID_PROP", f"{el_path}.children", "'children' must be a list of element IDs", "List string element IDs.")
        refs.extend(children)
    props = el.get("props") or {}
    if el_type == "Tabs":
        tabs = props.get("tabs")
        if not isinstance(tabs, list) or not tabs:
            raise IuiError("INVALID_PROP", f"{el_path}.props.tabs", "Tabs requires non-empty 'tabs' list", "Add at least one tab.")
        for idx, tab in enumerate(tabs):
            if not isinstance(tab, dict) or not isinstance(tab.get("child"), str):
                raise IuiError("INVALID_PROP", f"{el_path}.props.tabs[{idx}].child", "Each tab must name a 'child' element ID", "Set 'child'.")
            refs.append(tab["child"])
    elif el_type == "Topbar" and props.get("rightChild") is not None:
        rc = props["rightChild"]
        if not isinstance(rc, str):
            raise IuiError("INVALID_PROP", f"{el_path}.props.rightChild", "'rightChild' must be an element ID string", "Pass an element ID.")
        refs.append(rc)
    return refs


def _verify_single_parent_tree(root: Any, elements: dict[str, dict[str, Any]]) -> set[str]:
    if not isinstance(root, str) or root not in elements:
        raise IuiError("MISSING_ROOT", "$.root", f"Root element not found: {root!r}", "Set 'root' to a key in 'elements'.")
    visited: set[str] = set()
    active: set[str] = set()

    def walk(eid: str, depth: int) -> None:
        if depth > MAX_TREE_DEPTH:
            raise IuiError("LIMIT_EXCEEDED", f"$.elements.{eid}", f"Tree depth exceeds {MAX_TREE_DEPTH}", "Flatten layout nesting.")
        active.add(eid)
        visited.add(eid)
        for cid in _child_ids_of(elements[eid], f"$.elements.{eid}"):
            if cid not in elements:
                raise IuiError("MISSING_CHILD", f"$.elements.{eid}", f"Referenced child not found: {cid!r}", "Add child to 'elements'.")
            if cid in active:
                raise IuiError("ELEMENT_CYCLE", f"$.elements.{eid}", f"Cycle detected referencing {cid!r}", "Remove circular child link.")
            if cid in visited:
                raise IuiError("DUPLICATE_CHILD_REF", f"$.elements.{eid}", f"Element {cid!r} referenced more than once", "Give each child a unique element ID.")
            walk(cid, depth + 1)
        active.remove(eid)

    walk(root, 1)
    return visited


def _check_v2_element_shell(
    eid: str,
    raw: Any,
    state: dict[str, Any],
    extra_patches: list[tuple[str, dict[str, Any]]],
    non_num_targets: set[str],
) -> dict[str, Any]:
    path = f"$.elements.{eid}"
    if not isinstance(eid, str) or not ELEMENT_ID_RE.match(eid) or eid in FORBIDDEN_KEYS:
        raise IuiError("FORBIDDEN_KEY", path, f"Invalid element id: {eid!r}", "Use [A-Za-z0-9_.:-]{1,64}.")
    if not isinstance(raw, dict):
        raise IuiError("INVALID_SPEC", path, "Element must be an object", "Provide { type, props? }.")
    if "repeat" in raw:
        raise IuiError("UNSUPPORTED_REPEAT", f"{path}.repeat", "'repeat' is reserved for Stage 2", "Expand elements explicitly in Stage 1.")
    extra_top = set(raw) - ELEMENT_TOP_KEYS
    if extra_top:
        raise IuiError("INVALID_SPEC", path, f"Unknown element key(s): {', '.join(sorted(extra_top))}", "Use only type, props, children, visible, on.")
    el_type = raw.get("type")
    if not isinstance(el_type, str) or el_type not in CATALOG:
        raise IuiError("UNKNOWN_TYPE", f"{path}.type", f"Unknown component type: {el_type!r}", f"Allowed types: {', '.join(CATALOG)}.")
    props = raw.get("props")
    props = {} if props is None else props
    if not isinstance(props, dict):
        raise IuiError("INVALID_PROP", f"{path}.props", "'props' must be an object", "Pass a JSON object.")
    bad_reserved = RESERVED_TOP_KEYS.intersection(props)
    if bad_reserved:
        key = min(bad_reserved)
        raise IuiError("RESERVED_KEY_IN_PROPS", f"{path}.props.{key}", f"'{key}' belongs on the element top level, not inside props", f"Move '{key}' out of props.")
    check_allowed_props(el_type, props, f"{path}.props")
    if raw.get("visible") is not None:
        _validate_visible(raw["visible"], f"{path}.visible", state)
    if raw.get("on") is not None:
        _validate_on(raw["on"], f"{path}.on", state, extra_patches, non_num_targets)
    # Formula rows, table cells and icon nodes receive compiled fields during validation.
    return {**raw, "type": el_type, "props": deepcopy(props)}


def _collect_slider(
    eid: str,
    props: dict[str, Any],
    numeric_state: dict[str, float],
    slider_grids: dict[str, list[float]],
    slider_bounds: dict[str, tuple[float, float]],
) -> None:
    path = f"$.elements.{eid}.props"
    bind = props.get("bind")
    if not isinstance(bind, str) or bind not in numeric_state:
        raise IuiError("INVALID_PROP", f"{path}.bind", f"Slider 'bind' must reference a numeric state key: {bind!r}", "Declare numeric initial value in 'state'.")
    if bind in slider_grids:
        raise IuiError("INVALID_PROP", f"{path}.bind", f"Duplicate Slider binding to state key {bind!r}", "Bind each state key to at most one Slider.")
    vals = slider_grid_values(props.get("min"), props.get("max"), props.get("step", 1), path)
    lo, hi = float(props["min"]), float(props["max"])
    if not (lo <= numeric_state[bind] <= hi):
        raise IuiError("INVALID_PROP", f"{path}.bind", f"Initial state {bind}={numeric_state[bind]} outside [{lo}, {hi}]", "Align initial state with slider bounds.")
    slider_grids[bind] = vals
    slider_bounds[bind] = (lo, hi)


def _preset_bar_patches(eid: str, p: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    presets = p.get("presets")
    if not isinstance(presets, list) or not presets:
        raise IuiError("INVALID_PROP", f"$.elements.{eid}.props.presets", "PresetBar requires non-empty 'presets'", "Add at least one preset.")
    out: list[tuple[str, dict[str, Any]]] = []
    for idx, pr in enumerate(presets):
        if not isinstance(pr, dict) or not isinstance(pr.get("values"), dict):
            raise IuiError("INVALID_PROP", f"$.elements.{eid}.props.presets[{idx}]", "Each preset needs 'values' object", "Provide values map.")
        check_display_fields(pr, f"$.elements.{eid}.props.presets[{idx}]")
        out.append((f"$.elements.{eid}.props.presets[{idx}].values", pr["values"]))
    return out


def _collect_widget_patches(
    elements: dict[str, dict[str, Any]],
    reachable: set[str],
    non_num_targets: set[str],
) -> list[tuple[str, dict[str, Any]]]:
    patches: list[tuple[str, dict[str, Any]]] = []
    for eid in reachable:
        el = elements[eid]
        t, p = el["type"], el["props"]
        if t == "PresetBar":
            patches.extend(_preset_bar_patches(eid, p))
        elif t == "SegmentedControl" and isinstance(p.get("bind"), str):
            opts = p.get("options")
            if not isinstance(opts, list) or not opts:
                raise IuiError("INVALID_PROP", f"$.elements.{eid}.props.options", "SegmentedControl requires non-empty 'options' list", "Fix options list.")
            for idx, opt in enumerate(opts):
                if isinstance(opt, dict) and "value" in opt:
                    patches.append((f"$.elements.{eid}.props.options[{idx}]", {p["bind"]: opt["value"]}))
        elif t in ("Toggle", "Tabs", "PixelNodes") and isinstance(p.get("bind"), str):
            non_num_targets.add(p["bind"])
    return patches


def _build_extra_envs(
    patches: list[tuple[str, dict[str, Any]]],
    numeric_state: dict[str, float],
    slider_bounds: dict[str, tuple[float, float]],
    non_num_targets: set[str],
) -> list[dict[str, float]]:
    envs: list[dict[str, float]] = [dict(numeric_state)]
    for ppath, patch in patches:
        merged = dict(numeric_state)
        for k, v in patch.items():
            if k in slider_bounds:
                lo, hi = slider_bounds[k]
                if not is_real_number(v) or not (lo <= float(v) <= hi):
                    raise IuiError("INVALID_PROP", f"{ppath}.{k}", f"Value {v!r} outside slider bounds [{lo}, {hi}]", "Keep preset/action values within slider bounds.")
            if is_real_number(v):
                merged[k] = float(v)
            else:
                non_num_targets.add(k)
        envs.append(merged)
    return envs


def _check_bound_values(
    elements: dict[str, dict[str, Any]], reachable: set[str],
    state: dict[str, Any], patches: list[tuple[str, dict[str, Any]]],
) -> None:
    keys = {
        elements[eid]["props"].get(field)
        for eid in reachable for field in ("bind", "focusBind")
        if isinstance(elements[eid]["props"].get(field), str)
    }
    if not keys:
        return
    for key in keys:
        check_scalar(state.get(key), f"$.state.{key}")
    for path, patch in patches:
        for key in keys.intersection(patch):
            check_scalar(patch[key], f"{path}.{key}")
    for eid in reachable:
        click = (elements[eid].get("on") or {}).get("click", {})
        if click.get("action") in ("setState", "toggleState") and "path" in click:
            path = f"$.elements.{eid}.on.click.path"
            segments = validate_pointer(click["path"], path)
            if len(segments) > 1 and segments[0] in keys:
                raise IuiError("INVALID_PROP", path, "A scalar binding cannot have child fields", "Write directly to the bound key.")


def _check_v2_header(spec: dict[str, Any]) -> None:
    _check_forbidden_recursive(spec, "$")
    for key in spec:
        if key not in V2_ROOT_KEYS:
            raise IuiError("INVALID_SPEC", f"$.{key}", "Unknown root field", f"Use only {', '.join(V2_ROOT_KEYS)}.")
    if "title" in spec and not isinstance(spec["title"], str):
        raise IuiError("INVALID_SPEC", "$.title", "Document title must be a string", "Use a text title or omit it.")
    lang = spec.get("lang", "ru")
    if lang not in ("ru", "en"):
        raise IuiError("INVALID_SPEC", "$.lang", "Unsupported widget language", "Use 'ru' or 'en'.")


def _numeric_controls(
    elements: dict[str, dict[str, Any]], reachable: set[str], numeric_state: dict[str, float],
) -> tuple[dict[str, list[float]], dict[str, tuple[float, float]]]:
    slider_grids: dict[str, list[float]] = {}
    slider_bounds: dict[str, tuple[float, float]] = {}
    for eid in reachable:
        if elements[eid]["type"] == "Slider":
            _collect_slider(eid, elements[eid]["props"], numeric_state, slider_grids, slider_bounds)

    slider_keys = set(slider_bounds)
    for eid in reachable:
        if elements[eid]["type"] == "Plot":
            collect_plot_cursor(elements[eid]["props"], f"$.elements.{eid}.props", numeric_state, slider_grids, slider_keys)
    return slider_grids, slider_bounds


def _validate_v2(spec: dict[str, Any]) -> dict[str, Any]:
    _check_v2_header(spec)
    lang = spec.get("lang", "ru")
    state = spec.get("state")
    state = {} if state is None else state
    if not isinstance(state, dict):
        raise IuiError("INVALID_SPEC", "$.state", "'state' must be an object", "Provide key-value state.")
    if len(state) > MAX_STATE_KEYS:
        raise IuiError("LIMIT_EXCEEDED", "$.state", f"State exceeds {MAX_STATE_KEYS} keys", "Reduce state keys.")

    raw_elements = spec.get("elements")
    if not isinstance(raw_elements, dict):
        raise IuiError("INVALID_SPEC", "$.elements", "'elements' must be an object", "Map element IDs to element definitions.")
    if len(raw_elements) > MAX_ELEMENTS:
        raise IuiError("LIMIT_EXCEEDED", "$.elements", f"Too many elements (max {MAX_ELEMENTS})", "Keep spec concise.")
    _check_no_internal_keys_recursive(raw_elements, "$.elements")

    extra_patches: list[tuple[str, dict[str, Any]]] = []
    non_num_targets: set[str] = set()
    elements = {eid: _check_v2_element_shell(eid, raw, state, extra_patches, non_num_targets) for eid, raw in raw_elements.items()}
    root = spec.get("root")
    reachable = _verify_single_parent_tree(root, elements)

    numeric_state = {k: float(v) for k, v in state.items() if is_real_number(v)}
    derived_order, derived_deps = compile_derived_dag(spec.get("derived"), set(numeric_state))
    slider_grids, slider_bounds = _numeric_controls(elements, reachable, numeric_state)
    all_patches = extra_patches + _collect_widget_patches(elements, reachable, non_num_targets)
    _check_bound_values(elements, reachable, state, all_patches)
    extra_envs = _build_extra_envs(all_patches, numeric_state, slider_bounds, non_num_targets)
    # Moving one control preserves off-grid initial and preset values on the others.
    for key, grid in slider_grids.items():
        slider_grids[key] = sorted(set(grid).union(env[key] for env in extra_envs))

    ctx: dict[str, Any] = {
        "known_vars": set(numeric_state) | {k for k, _ in derived_order},
        "derived_names": {k for k, _ in derived_order},
        "numeric_state": numeric_state,
        "derived_order": derived_order,
        "derived_deps": derived_deps,
        "slider_grids": slider_grids,
        "extra_envs": extra_envs,
        "forbidden": FORBIDDEN_KEYS,
        "formula_vars": set(),
    }
    for eid in reachable:
        fn = PROP_VALIDATORS.get(elements[eid]["type"])
        if fn is not None:
            fn(elements[eid]["props"], f"$.elements.{eid}.props", ctx)

    _check_formula_type_safety(ctx["formula_vars"], derived_deps, non_num_targets, set(slider_grids))
    return {
        "version": 2,
        "lang": lang,
        "title": str(spec.get("title") or "EXPLAIN"),
        "root": root,
        "state": state,
        "derivedOrder": derived_order,
        "elements": {eid: el for eid, el in elements.items() if eid in reachable},
    }


def _check_formula_type_safety(
    formula_vars: set[str],
    derived_deps: dict[str, set[str]],
    non_num_targets: set[str],
    slider_keys: set[str],
) -> None:
    base_formula_vars: set[str] = set(slider_keys)
    for v in formula_vars:
        base_formula_vars.update(derived_deps.get(v, {v}))
    clashes = sorted(base_formula_vars & non_num_targets)
    if clashes:
        raise IuiError(
            "INVALID_PROP",
            "$.state",
            f"Numeric/slider variable(s) mutated with non-numeric value: {', '.join(clashes)}",
            "Do not bind Toggle/Tabs/non-numeric or nested-object actions to numeric variables.",
        )


def validate_spec(spec: Any) -> dict[str, Any]:
    """Validate a parsed v1 or v2 spec and return a normalized dict ready for rendering."""
    if not isinstance(spec, dict):
        raise IuiError("INVALID_SPEC", "$", "Top-level spec must be a JSON object", "Pass a JSON object.")
    version = spec.get("version", 1)
    if isinstance(version, bool) or version not in (1, 2):
        raise IuiError("INVALID_SPEC", "$.version", f"Unsupported spec version: {version!r}", "Use version 1 (or omit) or version 2.")
    if version == 1:
        _check_forbidden_recursive(spec, "$")
        return _validate_v1(spec)
    return _validate_v2(spec)

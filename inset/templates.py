"""High-signal layout templates (layout != data) expanding compact JSON to version 2 specs."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from .ast_eval import is_real_number
from .errors import IuiError
from .figures import FIGURES, figure_for
from .validate_props import PROP_VALIDATORS, PROVENANCE_KINDS


@dataclass(frozen=True)
class TemplateMeta:
    name: str
    summary: str
    required_keys: tuple[str, ...]
    optional_keys: tuple[str, ...]


TEMPLATE_SPECS: dict[str, TemplateMeta] = {
    "lab": TemplateMeta(
        "lab",
        "Interactive drawing with draggable controls. Choose " + ", ".join(
            f"{name}({', '.join(figure.controls)})" for name, figure in FIGURES.items()
        ) + ". Supply overrides as a params object.",
        ("figure",),
        ("params", "title"),
    ),
    "trend": TemplateMeta(
        "trend",
        "Ordered observations, equally spaced (1..256 numbers within ±1e9, up to 6 decimals, null for gaps). "
        "Select a point to compare with the first known value.",
        ("title", "values"),
        ("labels", "unit", "provenance", "provenanceKind", "footer"),
    ),
    "list": TemplateMeta(
        "list",
        "Searchable list with side-by-side detail on desktop and a return button on phones. "
        "Each item: {title, summary?, group?, provenance?, provenanceKind?, detail}. "
        "Set detail to text, {values, labels?, unit?, title?} for a plot, "
        "{figure, params?, title?} for a drawing, or {steps, formulas?} for numbered steps.",
        ("title", "items"),
        ("provenance", "provenanceKind"),
    ),
    "architecture": TemplateMeta(
        "architecture",
        "Selectable stages with details. Omit icons for numbered steps. Set preset to flow, queue, memory or packets to animate.",
        ("title", "nodes"),
        ("provenance", "provenanceKind", "metrics", "caption", "preset", "steps", "formulas", "footer"),
    ),
    "compare": TemplateMeta(
        "compare",
        "Side-by-side trade-off or competitor comparison (Topbar + Metrics + Tabs[Table+Matrix, Verdict])",
        ("title", "columns", "rows"),
        ("provenance", "provenanceKind", "metrics", "align", "scores", "verdictColumns", "verdictRows", "verdictAlign", "compareTab", "verdictTab", "footer"),
    ),
    "simulator": TemplateMeta(
        "simulator",
        "Interactive sliders. Supply a plot, live metrics or both. Omit metrics when the plot already shows the answer.",
        ("title", "state", "sliders"),
        ("provenance", "provenanceKind", "derived", "presets", "metrics", "plot", "grid", "matrix", "copy", "footer"),
    ),
    "audit": TemplateMeta(
        "audit",
        "Structured review, health or diff audit (Topbar + Metrics + Tabs[Findings Table, Coverage Matrix, optional Diff])",
        ("title", "metrics", "columns", "rows"),
        ("provenance", "provenanceKind", "align", "total", "coverage", "diff", "findingsTab", "coverageTab", "diffTab", "footer"),
    ),
}


_ARCH_NODE_KEYS = frozenset({"id", "icon", "bitmap", "label", "tag", "detail"})
_LIST_ITEM_KEYS = frozenset({"title", "detail", "summary", "group", "provenance", "provenanceKind"})
_LIST_STEP_KEYS = frozenset({"label", "bars"})
_LIST_DETAIL_MODES: dict[str, tuple[str, frozenset[str]]] = {
    "values": ("Plot", frozenset({"values", "labels", "unit", "title"})),
    "figure": ("Blueprint", frozenset({"figure", "params", "title"})),
    "steps": ("Blueprint", frozenset({"steps", "formulas"})),
}


def _req_str(data: dict[str, Any], key: str, tpl: str) -> str:
    val = data.get(key)
    if not isinstance(val, str) or not val.strip():
        raise IuiError("INVALID_TEMPLATE", f"$.{key}", f"Template '{tpl}' requires non-empty string '{key}'", f"Provide '{key}'.")
    return val


def _opt_str(data: dict[str, Any], key: str, tpl: str) -> str | None:
    if key not in data or data[key] is None:
        return None
    val = data[key]
    if not isinstance(val, str) or not val.strip():
        raise IuiError("INVALID_TEMPLATE", f"$.{key}", f"Template '{tpl}' field '{key}' must be a non-empty string", f"Pass a string for '{key}'.")
    return val


def _opt_dict(data: dict[str, Any], key: str, tpl: str) -> dict[str, Any] | None:
    if key not in data or data[key] is None:
        return None
    val = data[key]
    if not isinstance(val, dict):
        raise IuiError("INVALID_TEMPLATE", f"$.{key}", f"Template '{tpl}' field '{key}' must be an object", f"Pass an object for '{key}'.")
    return dict(val)


def _req_list(data: dict[str, Any], key: str, tpl: str) -> list[Any]:
    val = data.get(key)
    if not isinstance(val, list) or not val:
        raise IuiError("INVALID_TEMPLATE", f"$.{key}", f"Template '{tpl}' requires non-empty list '{key}'", f"Provide '{key}' list.")
    return val


def _check_public_key(key: Any, path: str, label: str) -> None:
    if not isinstance(key, str):
        raise IuiError("INVALID_TEMPLATE", path, f"Non-string key {label}", "Use strings for all object keys.")
    if key.startswith("_"):
        raise IuiError("INVALID_TEMPLATE", f"{path}.{key}", f"Forbidden internal key {key!r} {label}", "Remove keys starting with '_'.")


def _check_template_keys(data: dict[str, Any], meta: TemplateMeta) -> None:
    allowed = set(meta.required_keys) | set(meta.optional_keys) | {"template", "lang"}
    for key in data:
        _check_public_key(key, "$", f"in template '{meta.name}'")
        if key not in allowed:
            raise IuiError(
                "INVALID_TEMPLATE",
                f"$.{key}",
                f"Unknown key {key!r} for template '{meta.name}'",
                f"Allowed keys: {', '.join(sorted(allowed))}.",
            )


def _add_metrics(elements: dict[str, Any], root_kids: list[str], metrics: Any, tpl: str) -> None:
    if metrics is None:
        return
    if not isinstance(metrics, list) or not metrics or len(metrics) > 4:
        raise IuiError("INVALID_TEMPLATE", "$.metrics", f"Template '{tpl}' metrics must be list of 1..4 objects", "Pass 1..4 metric dicts.")
    ids: list[str] = []
    for idx, item in enumerate(metrics):
        if not isinstance(item, dict):
            raise IuiError("INVALID_TEMPLATE", f"$.metrics[{idx}]", "Each metric must be an object", "Use { label, value|formula }.")
        mid = f"m_{idx}"
        elements[mid] = {"type": "Metric", "props": dict(item)}
        ids.append(mid)
    elements["metrics"] = {"type": "Grid", "props": {"columns": len(ids), "gap": "sm"}, "children": ids}
    root_kids.append("metrics")


def _add_footer(elements: dict[str, Any], root_kids: list[str], data: dict[str, Any], tpl: str) -> None:
    footer = _opt_str(data, "footer", tpl)
    if footer is not None:
        elements["foot"] = {"type": "Text", "props": {"variant": "caption", "text": footer}}
        root_kids.append("foot")


def _base_doc(data: dict[str, Any], tpl: str, default_prov_kind: str) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    title = _req_str(data, "title", tpl)
    top_props: dict[str, Any] = {"bracket": title, "provenanceKind": data.get("provenanceKind", default_prov_kind)}
    prov = _opt_str(data, "provenance", tpl)
    if prov is not None:
        top_props["provenance"] = prov
    elements: dict[str, Any] = {"top": {"type": "Topbar", "props": top_props}}
    root_kids = ["top"]
    _add_metrics(elements, root_kids, data.get("metrics"), tpl)
    return elements, root_kids, {"version": 2, "lang": data.get("lang", "ru"), "title": title, "root": "root", "elements": elements}


def _expand_lab(data: dict[str, Any]) -> dict[str, Any]:
    figure = figure_for(data.get("figure"), "$.figure")
    lang = data.get("lang", "ru")
    props = {k: data[k] for k in ("figure", "params", "title") if k in data}
    title = data.get("title", figure.title_en if lang == "en" else figure.title)
    return {
        "version": 2, "lang": lang, "title": title, "root": "figure",
        "elements": {"figure": {"type": "Blueprint", "props": props}},
    }


def _plot_props_from_trend(data: dict[str, Any], path: str, tpl: str) -> dict[str, Any]:
    values = data.get("values")
    if not isinstance(values, list) or not values:
        raise IuiError("INVALID_TEMPLATE", f"{path}.values", f"Template '{tpl}' requires non-empty list 'values'", "Provide 'values' list.")
    props: dict[str, Any] = {"values": list(values)}
    if "labels" in data:
        labels = data["labels"]
        props["labels"] = list(labels) if isinstance(labels, list) else labels
    return props


def _expand_trend(data: dict[str, Any]) -> dict[str, Any]:
    elements, root_kids, doc = _base_doc(data, "trend", "fact")
    props = _plot_props_from_trend(data, "$", "trend")
    if (unit := _opt_str(data, "unit", "trend")) is not None:
        props["yUnit"] = unit
    elements["plot"] = {"type": "Plot", "props": props}
    root_kids.append("plot")
    _add_footer(elements, root_kids, data, "trend")
    elements["root"] = {"type": "Stack", "props": {"surface": "panel"}, "children": root_kids}
    return doc


def _check_object_keys(obj: dict[str, Any], allowed: frozenset[str], path: str, label: str) -> None:
    for key in obj:
        _check_public_key(key, path, f"on {label}")
        if key not in allowed:
            raise IuiError("INVALID_TEMPLATE", f"{path}.{key}", f"Invalid key {key!r} on {label}", f"Allowed: {', '.join(sorted(allowed))}.")


def _req_nonempty_str(val: Any, path: str, label: str) -> str:
    if not isinstance(val, str) or not val.strip():
        raise IuiError("INVALID_TEMPLATE", path, f"{label} must be a non-empty string", f"Pass a non-empty string for {label}.")
    return val


def _list_steps_props(detail: dict[str, Any], dpath: str) -> dict[str, Any]:
    raw_steps = detail["steps"]
    if not isinstance(raw_steps, list) or not raw_steps:
        raise IuiError("INVALID_TEMPLATE", f"{dpath}.steps", "List steps detail requires non-empty 'steps' list", "Provide [{ label, bars? }].")
    steps: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_steps):
        spath = f"{dpath}.steps[{idx}]"
        if not isinstance(raw, dict):
            raise IuiError("INVALID_TEMPLATE", spath, "Each Blueprint step must be an object", "Use { label, bars? }.")
        _check_object_keys(raw, _LIST_STEP_KEYS, spath, "list Blueprint step")
        step: dict[str, Any] = {"label": _req_nonempty_str(raw.get("label"), f"{spath}.label", "Blueprint step 'label'")}
        if "bars" in raw:
            bars = raw["bars"]
            if not isinstance(bars, list):
                raise IuiError("INVALID_TEMPLATE", f"{spath}.bars", "Blueprint step 'bars' must be a list", "Pass a list of finite numbers.")
            for bidx, bar in enumerate(bars):
                if not is_real_number(bar):
                    raise IuiError(
                        "INVALID_TEMPLATE",
                        f"{spath}.bars[{bidx}]",
                        "Blueprint step bar must be a finite number",
                        "Pass finite numbers (not booleans or strings).",
                    )
            step["bars"] = list(bars)
        steps.append(step)
    props: dict[str, Any] = {"steps": steps}
    if "formulas" in detail:
        formulas = detail["formulas"]
        if not isinstance(formulas, list):
            raise IuiError("INVALID_TEMPLATE", f"{dpath}.formulas", "Blueprint 'formulas' must be a list of strings", "Pass a list of non-empty strings.")
        props["formulas"] = [_req_nonempty_str(line, f"{dpath}.formulas[{idx}]", "Blueprint formula line") for idx, line in enumerate(formulas)]
    return props


def _list_detail_mode(raw_detail: dict[str, Any], dpath: str) -> tuple[str, str]:
    for key in raw_detail:
        _check_public_key(key, dpath, "on list item detail")
    modes = [key for key in _LIST_DETAIL_MODES if key in raw_detail]
    if len(modes) != 1:
        if not modes:
            hint = "Use text, {values, labels?, unit?, title?}, {figure, params?, title?}, or {steps, formulas?}."
            if "template" in raw_detail:
                hint = f"Nested templates are not allowed; {hint[0].lower()}{hint[1:]}"
            raise IuiError("INVALID_TEMPLATE", dpath, "List item detail object must contain exactly one of 'values', 'figure', or 'steps'", hint)
        raise IuiError("INVALID_TEMPLATE", dpath, f"List item detail mixes modes: {', '.join(modes)}", "Keep exactly one of 'values', 'figure', or 'steps'.")
    mode = modes[0]
    el_type, allowed = _LIST_DETAIL_MODES[mode]
    _check_object_keys(raw_detail, allowed, dpath, f"list {'plot' if mode == 'values' else mode} detail")
    return mode, el_type


def _list_detail_element(raw_detail: Any, dpath: str, row_title: str) -> dict[str, Any]:
    if isinstance(raw_detail, str):
        if not raw_detail.strip():
            raise IuiError("INVALID_TEMPLATE", dpath, "List item requires non-empty string 'detail'", "Provide text or a plot/figure/steps object.")
        return {"type": "Text", "props": {"variant": "note", "text": raw_detail}}
    if not isinstance(raw_detail, dict):
        raise IuiError("INVALID_TEMPLATE", dpath, "List item 'detail' must be a non-empty string or object", "Pass text or {values|figure|steps, ...}.")
    mode, el_type = _list_detail_mode(raw_detail, dpath)
    if mode == "values":
        props = _plot_props_from_trend(raw_detail, dpath, "list")
        if "unit" in raw_detail:
            props["yUnit"] = _req_nonempty_str(raw_detail["unit"], f"{dpath}.unit", "Plot detail 'unit'")
        props["title"] = _req_nonempty_str(raw_detail["title"], f"{dpath}.title", "Plot detail 'title'") if "title" in raw_detail else row_title
    elif mode == "figure":
        props = {"figure": raw_detail["figure"]}
        if "params" in raw_detail:
            props["params"] = deepcopy(raw_detail["params"])
        if "title" in raw_detail:
            props["title"] = _req_nonempty_str(raw_detail["title"], f"{dpath}.title", "Figure detail 'title'")
    else:
        props = _list_steps_props(raw_detail, dpath)
    PROP_VALIDATORS[el_type](deepcopy(props), dpath, {})
    return {"type": el_type, "props": props}


def _parse_list_item(raw: Any, idx: int) -> tuple[dict[str, Any], dict[str, Any]]:
    ipath = f"$.items[{idx}]"
    if not isinstance(raw, dict):
        raise IuiError("INVALID_TEMPLATE", ipath, "Each list item must be an object", "Use { title, detail, summary?, group?, provenance?, provenanceKind? }.")
    _check_object_keys(raw, _LIST_ITEM_KEYS, ipath, "list item")
    title = _req_nonempty_str(raw.get("title"), f"{ipath}.title", "List item 'title'")
    tab: dict[str, Any] = {"id": f"item_{idx}", "label": title, "child": f"row_{idx}"}
    for opt in ("summary", "group", "provenance"):
        if opt in raw:
            tab[opt] = _req_nonempty_str(raw[opt], f"{ipath}.{opt}", f"List item field '{opt}'")
    if "provenanceKind" in raw:
        kind = raw["provenanceKind"]
        if not isinstance(kind, str) or kind not in PROVENANCE_KINDS:
            raise IuiError(
                "INVALID_PROP",
                f"{ipath}.provenanceKind",
                f"Invalid provenanceKind: {kind!r}",
                f"Use one of: {', '.join(sorted(PROVENANCE_KINDS))}.",
            )
        tab["provenanceKind"] = kind
    return tab, _list_detail_element(raw.get("detail"), f"{ipath}.detail", title)


def _expand_list(data: dict[str, Any]) -> dict[str, Any]:
    elements, root_kids, doc = _base_doc(data, "list", "fact")
    raw_items = _req_list(data, "items", "list")
    tabs: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_items):
        tab, element = _parse_list_item(raw, idx)
        elements[tab["child"]] = element
        tabs.append(tab)
    elements["tabs"] = {"type": "Tabs", "props": {"layout": "list", "tabs": tabs}}
    if "provenance" not in data and "provenanceKind" not in data:
        doc["root"] = "tabs"
        del elements["top"]
        return doc
    root_kids.append("tabs")
    elements["root"] = {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": root_kids}
    return doc


def _parse_arch_node(raw: Any, idx: int, seen_ids: set[str]) -> tuple[str, dict[str, Any], str]:
    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str) or not raw["id"].strip():
        raise IuiError("INVALID_TEMPLATE", f"$.nodes[{idx}]", "Each architecture node requires non-empty string 'id'", "Add node id.")
    _check_object_keys(raw, _ARCH_NODE_KEYS, f"$.nodes[{idx}]", "architecture node")
    nid = raw["id"]
    if nid in seen_ids:
        raise IuiError("INVALID_TEMPLATE", f"$.nodes[{idx}].id", f"Duplicate node id: {nid!r}", "Use unique node ids.")
    seen_ids.add(nid)
    detail = raw.get("detail")
    if detail is not None and not isinstance(detail, str):
        raise IuiError("INVALID_TEMPLATE", f"$.nodes[{idx}].detail", "Node 'detail' must be a string", "Pass string detail.")
    node_item = {k: v for k, v in raw.items() if k != "detail"}
    return nid, node_item, (detail if detail is not None else str(raw.get("label") or ""))


def _expand_architecture(data: dict[str, Any]) -> dict[str, Any]:
    elements, root_kids, doc = _base_doc(data, "architecture", "fact")
    raw_nodes = _req_list(data, "nodes", "architecture")
    nodes: list[dict[str, Any]] = []
    state_map: dict[str, str] = {}
    focus_map: dict[str, float] = {}
    seen_ids: set[str] = set()
    count = len(raw_nodes)
    for idx, raw in enumerate(raw_nodes):
        nid, node_item, detail = _parse_arch_node(raw, idx, seen_ids)
        nodes.append(node_item)
        state_map[nid] = detail
        focus_map[nid] = round((idx + 0.5) / count, 4)

    elements["nodes"] = {"type": "PixelNodes", "props": {"bind": "node", "nodes": nodes}}
    stage_kids = ["nodes"]
    if preset := _opt_str(data, "preset", "architecture"):
        elements["canvas"] = {
            "type": "PixelCanvas",
            "props": {"preset": preset, "focusBind": "node", "focusMap": focus_map, "width": 216, "height": 12, "showControls": True},
        }
        stage_kids.append("canvas")
    if any(raw.get("detail") for raw in raw_nodes):
        elements["detail"] = {"type": "Text", "props": {"variant": "note", "bind": "node", "stateMap": state_map}}
        stage_kids.append("detail")
    caption = _opt_str(data, "caption", "architecture")
    if preset or caption:
        stage_props = {"caption": caption} if caption is not None else {}
        elements["stage"] = {"type": "Stage", "props": stage_props, "children": stage_kids}
        root_kids.append("stage")
    else:
        root_kids.extend(stage_kids)

    if data.get("steps") is not None:
        bp_props: dict[str, Any] = {"steps": data["steps"]}
        if data.get("formulas") is not None:
            bp_props["formulas"] = data["formulas"]
        elements["blueprint"] = {"type": "Blueprint", "props": bp_props}
        root_kids.append("blueprint")

    _add_footer(elements, root_kids, data, "architecture")
    elements["root"] = {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": root_kids}
    doc["state"] = {"node": nodes[0]["id"]}
    return doc


def _expand_compare(data: dict[str, Any]) -> dict[str, Any]:
    elements, root_kids, doc = _base_doc(data, "compare", "fact")
    cols = _req_list(data, "columns", "compare")
    rows = _req_list(data, "rows", "compare")
    tbl_props: dict[str, Any] = {"columns": cols, "rows": rows, "sortable": True}
    if data.get("align") is not None:
        tbl_props["align"] = data["align"]
    elements["tbl_cmp"] = {"type": "Table", "props": tbl_props}
    cmp_kids = ["tbl_cmp"]
    if data.get("scores") is not None:
        elements["mat_scores"] = {"type": "Matrix", "props": {"rows": data["scores"]}}
        cmp_kids.append("mat_scores")
    elements["tab_cmp"] = {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": cmp_kids}

    has_vc = data.get("verdictColumns") is not None
    has_vr = data.get("verdictRows") is not None
    if has_vc != has_vr or (data.get("verdictAlign") is not None and not has_vc):
        raise IuiError("INVALID_TEMPLATE", "$.verdictRows", "Template 'compare' requires both 'verdictColumns' and 'verdictRows' together", "Provide both or omit both.")
    if has_vc and has_vr:
        v_props: dict[str, Any] = {"columns": data["verdictColumns"], "rows": data["verdictRows"], "sortable": True}
        if data.get("verdictAlign") is not None:
            v_props["align"] = data["verdictAlign"]
        elements["tbl_verdict"] = {"type": "Table", "props": v_props}
        en = doc["lang"] == "en"
        c_label = _opt_str(data, "compareTab", "compare") or ("Compare" if en else "Сравнение")
        v_label = _opt_str(data, "verdictTab", "compare") or ("Verdict" if en else "Вывод")
        elements["tabs"] = {
            "type": "Tabs",
            "props": {
                "bind": "tab",
                "tabs": [
                    {"id": "compare", "label": c_label, "bracket": c_label.upper(), "child": "tab_cmp"},
                    {"id": "verdict", "label": v_label, "bracket": v_label.upper(), "child": "tbl_verdict"},
                ],
            },
        }
        root_kids.append("tabs")
        doc["state"] = {"tab": "compare"}
    else:
        root_kids.append("tab_cmp")

    _add_footer(elements, root_kids, data, "compare")
    elements["root"] = {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": root_kids}
    return doc


def _simulator_controls(elements: dict[str, Any], raw_sliders: list[Any]) -> None:
    s_ids: list[str] = []
    for idx, sl in enumerate(raw_sliders):
        if not isinstance(sl, dict):
            raise IuiError("INVALID_TEMPLATE", f"$.sliders[{idx}]", "Each slider must be an object", "Provide Slider props.")
        sid = f"sl_{idx}"
        elements[sid] = {"type": "Slider", "props": dict(sl)}
        s_ids.append(sid)
    elements["controls"] = {"type": "Grid", "props": {"columns": 2 if len(s_ids) >= 2 else 1, "gap": "md"}, "children": s_ids}


def _expand_simulator(data: dict[str, Any]) -> dict[str, Any]:
    state = data.get("state")
    if not isinstance(state, dict) or not state:
        raise IuiError("INVALID_TEMPLATE", "$.state", "Template 'simulator' requires non-empty 'state' object", "Provide initial numeric state.")
    plot = _opt_dict(data, "plot", "simulator")
    if plot is None or "metrics" in data:
        _req_list(data, "metrics", "simulator")
    elements, root_kids, doc = _base_doc(data, "simulator", "sim")
    doc["state"] = dict(state)
    if (derived := _opt_dict(data, "derived", "simulator")) is not None:
        doc["derived"] = derived

    if data.get("presets") is not None:
        elements["presets"] = {"type": "PresetBar", "props": {"presets": data["presets"]}}
        root_kids.append("presets")

    _simulator_controls(elements, _req_list(data, "sliders", "simulator"))
    if plot is not None:
        elements["plot"] = {"type": "Plot", "props": plot}
        root_kids.append("plot")
    root_kids.append("controls")
    if (grid := _opt_dict(data, "grid", "simulator")) is not None:
        elements["pgrid"] = {"type": "PixelGrid", "props": grid}
        root_kids.append("pgrid")
    if data.get("matrix") is not None:
        elements["mat"] = {"type": "Matrix", "props": {"rows": data["matrix"]}}
        root_kids.append("mat")
    if (copy := _opt_dict(data, "copy", "simulator")) is not None:
        elements["copy"] = {"type": "CopyButton", "props": copy}
        root_kids.append("copy")

    _add_footer(elements, root_kids, data, "simulator")
    elements["root"] = {"type": "Stack", "props": {"surface": "panel"}, "children": root_kids}
    return doc


def _expand_audit(data: dict[str, Any]) -> dict[str, Any]:
    _req_list(data, "metrics", "audit")
    cols = _req_list(data, "columns", "audit")
    rows = _req_list(data, "rows", "audit")
    elements, root_kids, doc = _base_doc(data, "audit", "fact")

    tbl_props: dict[str, Any] = {"columns": cols, "rows": rows, "sortable": True, "filterable": True}
    if data.get("align") is not None:
        tbl_props["align"] = data["align"]
    if data.get("total") is not None:
        tbl_props["total"] = data["total"]
    elements["tbl_findings"] = {"type": "Table", "props": tbl_props}

    en = doc["lang"] == "en"
    f_label = _opt_str(data, "findingsTab", "audit") or ("Findings" if en else "Находки")
    tabs: list[dict[str, Any]] = [{"id": "findings", "label": f_label, "bracket": f_label.upper(), "child": "tbl_findings"}]
    if data.get("coverage") is not None:
        elements["mat_cov"] = {"type": "Matrix", "props": {"rows": data["coverage"]}}
        c_label = _opt_str(data, "coverageTab", "audit") or ("Coverage" if en else "Покрытие")
        tabs.append({"id": "coverage", "label": c_label, "bracket": c_label.upper(), "child": "mat_cov"})
    if (diff := _opt_dict(data, "diff", "audit")) is not None:
        elements["diff_box"] = {"type": "Diff", "props": diff}
        d_label = _opt_str(data, "diffTab", "audit") or ("Before / after" if en else "Было / стало")
        tabs.append({"id": "diff", "label": d_label, "bracket": d_label.upper(), "child": "diff_box"})

    if len(tabs) > 1:
        elements["tabs"] = {"type": "Tabs", "props": {"bind": "tab", "tabs": tabs}}
        root_kids.append("tabs")
        doc["state"] = {"tab": "findings"}
    else:
        root_kids.append("tbl_findings")

    _add_footer(elements, root_kids, data, "audit")
    elements["root"] = {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": root_kids}
    return doc


_EXPANDERS = {
    "lab": _expand_lab,
    "trend": _expand_trend,
    "list": _expand_list,
    "architecture": _expand_architecture,
    "compare": _expand_compare,
    "simulator": _expand_simulator,
    "audit": _expand_audit,
}


def expand_template(data: Any, template_name: str | None = None) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise IuiError("INVALID_TEMPLATE", "$", "Template input must be a JSON object", "Pass a JSON object.")
    name = template_name if template_name is not None else data.get("template")
    if not isinstance(name, str) or name not in _EXPANDERS:
        valid = ", ".join(sorted(_EXPANDERS))
        raise IuiError("UNKNOWN_TEMPLATE", "$.template", f"Unknown template: {name!r}", f"Use one of: {valid}.")
    if template_name is not None and data.get("template") not in (None, template_name):
        raise IuiError("INVALID_TEMPLATE", "$.template", f"CLI --template {template_name!r} conflicts with payload template {data.get('template')!r}", "Match or omit payload 'template'.")
    _check_template_keys(data, TEMPLATE_SPECS[name])
    return _EXPANDERS[name](data)


def templates_catalog_json() -> dict[str, Any]:
    catalog: dict[str, Any] = {
        name: {
            "summary": meta.summary,
            "requiredKeys": list(meta.required_keys),
            "optionalKeys": ["lang", *meta.optional_keys],
        }
        for name, meta in TEMPLATE_SPECS.items()
    }
    catalog["lab"]["figures"] = {
        name: {key: control._asdict() for key, control in figure.controls.items()}
        for name, figure in FIGURES.items()
    }
    return catalog


def format_templates_text() -> str:
    lines = ['# Inset templates. Use --template <name> or include "template" in the input object.']
    for meta in TEMPLATE_SPECS.values():
        req = ", ".join(meta.required_keys)
        opt = ", ".join(("lang", *meta.optional_keys))
        lines.append(f"- {meta.name}: {meta.summary}\n  required: {req}\n  optional: {opt}")
    return "\n".join(lines) + "\n"

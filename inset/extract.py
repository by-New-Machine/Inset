"""Extract a Git diff, a history summary, or a GitHub pull request for Inset."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import (
    IuiError,
    build_html,
    parse_json_strict,
    validate_spec,
    write_output_atomic,
)
from ._process import run_process
from .plural import plural_form

MAX_TABLE_ROWS = 18
MAX_DIFF_LINES = 12
MAX_RECAP_COMMITS = 200
MAX_RECAP_DAYS = 3650
PLURAL_FORMS: dict[str, dict[str, tuple[str, ...]]] = {
    "en": {
        "file": ("file", "files"),
        "line": ("line", "lines"),
        "commit": ("commit", "commits"),
        "check": ("check", "checks"),
        "review": ("review", "reviews"),
    },
    "ru": {
        "file": ("файл", "файла", "файлов"),
        "file_loc": ("файле", "файлах", "файлах"),
        "line": ("строка", "строки", "строк"),
        "commit": ("коммит", "коммита", "коммитов"),
        "check": ("проверка", "проверки", "проверок"),
        "review": ("ревью", "ревью", "ревью"),
    },
}


def _pw(lang: str, key: str, count: int) -> str:
    forms = PLURAL_FORMS[lang].get(key) or PLURAL_FORMS[lang]["file"]
    return plural_form(count, forms)


def _pl(lang: str, key: str, count: int) -> str:
    return f"{count} {_pw(lang, key, count)}"

MAX_AREA_ROWS = 10

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "files": "Files",
        "files_touched": "Files touched",
        "added": "Added",
        "removed": "Removed",
        "net": "Net",
        "commits": "Commits",
        "checks_ok": "Checks OK",
        "tab_files": "files",
        "tab_changes": "before / after",
        "tab_checks": "checks",
        "tab_commits": "commits",
        "tab_areas": "areas",
        "br_files": "FILES",
        "br_changes": "BEFORE / AFTER",
        "br_checks": "CHECKS",
        "br_commits": "COMMITS",
        "br_areas": "AREAS",
        "col_file": "File",
        "col_check": "Check",
        "col_state": "State",
        "col_result": "Result",
        "col_hash": "Hash",
        "col_date": "Date",
        "col_author": "Author",
        "col_subject": "Subject",
        "col_churn": "Churn",
        "total": "Total",
        "no_changes": "(no changes)",
        "no_checks": "(no checks reported)",
        "no_files": "(no files)",
        "no_commits": "(no commits in range)",
        "no_files_changed": "(no files changed)",
        "no_removed": "(no removed lines)",
        "no_added": "(no added lines)",
        "no_reviews": "no reviews",
        "reviews_n": "{reviews}",
        "state_open": "open",
        "checks_ok_total": "{p}/{t} ok",
        "more_files": "… +{n} more {word}",
        "more_checks": "… +{n} more {word}",
        "more_commits": "+{n} more {word}",
        "area_files": "{n}f",
        "removed_tag": "REMOVED · {ref}",
        "added_tag": "ADDED · {ref}",
        "diff_del_cap": "-{lines} across {files}",
        "diff_add_cap": "+{lines} across {files}",
        "src_diff": "Source: git diff {ref} · {files}",
        "src_pr": "Source: gh pr view #{num} · +{a} / -{d}",
        "src_recap": "Source: git log ({scope}) · {commits}",
        "files_n": "{files}",
        "diff_prefix": "DIFF",
        "recap_prefix": "RECAP",
        "since_scope": "since {ref}",
        "days_scope": "last {d}d",
    },
    "ru": {
        "files": "Файлы",
        "files_touched": "Файлов затронуто",
        "added": "Добавлено",
        "removed": "Удалено",
        "net": "Итог",
        "commits": "Коммиты",
        "checks_ok": "Проверки",
        "tab_files": "файлы",
        "tab_changes": "было / стало",
        "tab_checks": "проверки",
        "tab_commits": "коммиты",
        "tab_areas": "области",
        "br_files": "ФАЙЛЫ",
        "br_changes": "БЫЛО / СТАЛО",
        "br_checks": "ПРОВЕРКИ",
        "br_commits": "КОММИТЫ",
        "br_areas": "ОБЛАСТИ",
        "col_file": "Файл",
        "col_check": "Проверка",
        "col_state": "Статус",
        "col_result": "Итог",
        "col_hash": "Хэш",
        "col_date": "Дата",
        "col_author": "Автор",
        "col_subject": "Описание",
        "col_churn": "Правки",
        "total": "Всего",
        "no_changes": "(нет изменений)",
        "no_checks": "(проверки не найдены)",
        "no_files": "(нет файлов)",
        "no_commits": "(нет коммитов за период)",
        "no_files_changed": "(изменённых файлов нет)",
        "no_removed": "(удалённых строк нет)",
        "no_added": "(добавленных строк нет)",
        "no_reviews": "без ревью",
        "reviews_n": "{reviews}",
        "state_open": "открыт",
        "checks_ok_total": "{p}/{t} ок",
        "more_files": "… ещё {files}",
        "more_checks": "… ещё {checks}",
        "more_commits": "ещё {commits}",
        "area_files": "{n} ф.",
        "removed_tag": "УДАЛЕНО · {ref}",
        "added_tag": "ДОБАВЛЕНО · {ref}",
        "diff_del_cap": "-{lines} в {files_loc}",
        "diff_add_cap": "+{lines} в {files_loc}",
        "src_diff": "Источник: git diff {ref} · {files}",
        "src_pr": "Источник: gh pr view #{num} · +{a} / -{d}",
        "src_recap": "Источник: git log ({scope}) · {commits}",
        "files_n": "{files}",
        "diff_prefix": "ДИФФ",
        "recap_prefix": "ИТОГИ",
        "since_scope": "с {ref}",
        "days_scope": "за {d} дн.",
    },
}


def run_cmd(cmd: list[str], cwd: str | None = None) -> str:
    try:
        res = run_process(cmd, cwd=cwd, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{cmd[0]} timed out after 30 seconds") from exc
    if res.returncode != 0:
        msg = res.stderr.strip() or res.stdout.strip() or f"command failed: {' '.join(cmd)}"
        raise RuntimeError(msg)
    return res.stdout


def _parse_numstat_rows(numstat: str) -> tuple[list[list[str]], int, int, int]:
    rows: list[list[str]] = []
    total_add = total_del = total_files = 0
    if not numstat:
        return rows, total_add, total_del, total_files
    for line in numstat.split("\n"):
        if not re.fullmatch(r"(?:[0-9]+\t[0-9]+|-\t-)\t[^\r\n]+", line):
            raise RuntimeError("unexpected git diff output: invalid numstat row")
        add_s, del_s, path = line.split("\t", 2)
        total_files += 1
        if add_s == "-" or del_s == "-":
            rows.append([path, "bin", "bin", "binary"])
            continue
        a, d = int(add_s), int(del_s)
        total_add += a
        total_del += d
        net = a - d
        rows.append([path, f"+{a}", f"-{d}", f"+{net}" if net > 0 else str(net)])
    return rows, total_add, total_del, total_files


def _parse_patch_preview(patch: str, lang: str = "en") -> tuple[list[str], list[str]]:
    tr = LABELS[lang]
    before_lines: list[str] = []
    after_lines: list[str] = []
    cur_file = ""
    for line in patch.splitlines():
        if len(before_lines) == len(after_lines) == MAX_DIFF_LINES:
            break
        if line.startswith(("--- a/", "+++ b/")):
            cur_file = line[6:]
        elif line.startswith(("-", "+")) and not line.startswith(("---", "+++")):
            target = before_lines if line.startswith("-") else after_lines
            if len(target) < MAX_DIFF_LINES:
                prefix = f"{Path(cur_file).name}: " if cur_file else ""
                target.append(f"{prefix}{line[1:].strip()}"[:110])
    return before_lines or [tr["no_removed"]], after_lines or [tr["no_added"]]


def build_diff_spec(numstat: str, patch: str, title: str, ref_label: str, lang: str = "en") -> dict[str, Any]:
    tr = LABELS[lang]
    rows, total_add, total_del, total_files = _parse_numstat_rows(numstat)
    shown_rows = rows[:MAX_TABLE_ROWS]
    if len(rows) > MAX_TABLE_ROWS:
        extra = len(rows) - MAX_TABLE_ROWS
        shown_rows.append([tr["more_files"].format(n=extra, word=_pw(lang, "file", extra), files=_pl(lang, "file", extra)), "", "", ""])

    before_lines, after_lines = _parse_patch_preview(patch, lang)
    net_total = total_add - total_del
    net_total_s = f"+{net_total}" if net_total > 0 else str(net_total)

    return {
        "version": 2,
        "lang": lang,
        "title": title,
        "state": {"tab": "files"},
        "root": "root",
        "elements": {
            "root": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["top", "metrics", "tabs", "foot"]},
            "top": {"type": "Topbar", "props": {"bracket": title, "provenance": f"git diff · {ref_label}", "provenanceKind": "fact"}},
            "metrics": {"type": "Grid", "props": {"columns": 4, "gap": "sm"}, "children": ["m_files", "m_add", "m_del", "m_net"]},
            "m_files": {"type": "Metric", "props": {"label": tr["files"], "value": str(total_files), "accent": True}},
            "m_add": {"type": "Metric", "props": {"label": tr["added"], "value": f"+{total_add}"}},
            "m_del": {"type": "Metric", "props": {"label": tr["removed"], "value": f"-{total_del}"}},
            "m_net": {"type": "Metric", "props": {"label": tr["net"], "value": net_total_s}},
            "tabs": {
                "type": "Tabs",
                "props": {
                    "bind": "tab",
                    "tabs": [
                        {"id": "files", "label": f"{tr['tab_files']} · {total_files}", "bracket": tr["br_files"], "child": "tbl_files"},
                        {"id": "changes", "label": tr["tab_changes"], "bracket": tr["br_changes"], "child": "diff_view"},
                    ],
                },
            },
            "tbl_files": {
                "type": "Table",
                "props": {
                    "columns": [tr["col_file"], "+", "-", tr["net"]],
                    "align": ["left", "right", "right", "right"],
                    "rows": shown_rows or [[tr["no_changes"], "0", "0", "0"]],
                    "total": [f"{tr['total']} ({total_files})", f"+{total_add}", f"-{total_del}", net_total_s],
                    "sortable": True,
                    "filterable": True,
                },
            },
            "diff_view": {
                "type": "Diff",
                "props": {
                    "before": {
                        "tag": tr["removed_tag"].format(ref=ref_label),
                        "lines": before_lines,
                        "caption": tr["diff_del_cap"].format(
                            lines=_pl(lang, "line", total_del),
                            files=_pl(lang, "file", total_files),
                            files_loc=_pl(lang, "file_loc" if lang == "ru" else "file", total_files),
                        ),
                    },
                    "after": {
                        "tag": tr["added_tag"].format(ref=ref_label),
                        "lines": after_lines,
                        "caption": tr["diff_add_cap"].format(
                            lines=_pl(lang, "line", total_add),
                            files=_pl(lang, "file", total_files),
                            files_loc=_pl(lang, "file_loc" if lang == "ru" else "file", total_files),
                        ),
                    },
                },
            },
            "foot": {"type": "Text", "props": {"variant": "caption", "text": tr["src_diff"].format(ref=ref_label, files=_pl(lang, "file", total_files))}},
        },
    }


def _collect_pr_checks(pr_data: dict[str, Any], lang: str = "en") -> tuple[list[list[str]], int, int]:
    tr = LABELS[lang]
    rows: list[list[str]] = []
    passed = total = 0
    for chk in pr_data.get("statusCheckRollup") or []:
        total += 1
        name = str(chk.get("name") or chk.get("context") or "check")
        status = str(chk.get("status") or chk.get("state") or "").lower()
        verdict = str(chk.get("conclusion") or "").lower() or status or "unknown"
        if verdict in ("success", "neutral", "skipped"):
            passed += 1
        if len(rows) < MAX_TABLE_ROWS:
            rows.append([name, status or "-", verdict])
    if total > MAX_TABLE_ROWS:
        extra = total - MAX_TABLE_ROWS
        rows.append([tr["more_checks"].format(n=extra, word=_pw(lang, "check", extra), checks=_pl(lang, "check", extra)), "", ""])
    return rows, passed, total


def _collect_pr_files(pr_data: dict[str, Any], lang: str = "en") -> list[list[str]]:
    tr = LABELS[lang]
    raw_files = pr_data.get("files") or []
    rows = [
        [str(f.get("path") or ""), f"+{int(f.get('additions') or 0)}", f"-{int(f.get('deletions') or 0)}"]
        for f in raw_files[:MAX_TABLE_ROWS]
    ]
    if len(raw_files) > MAX_TABLE_ROWS:
        extra = len(raw_files) - MAX_TABLE_ROWS
        rows.append([tr["more_files"].format(n=extra, word=_pw(lang, "file", extra), files=_pl(lang, "file", extra)), "", ""])
    return rows


def build_pr_spec(pr_data: dict[str, Any], lang: str = "en") -> dict[str, Any]:
    tr = LABELS[lang]
    num = pr_data.get("number", "?")
    pr_title = str(pr_data.get("title") or f"PR #{num}")
    state = str(pr_data.get("state") or "").lower()
    additions = int(pr_data.get("additions") or 0)
    deletions = int(pr_data.get("deletions") or 0)
    changed = int(pr_data.get("changedFiles") or 0)
    check_rows, passed, total_checks = _collect_pr_checks(pr_data, lang)
    file_rows = _collect_pr_files(pr_data, lang)
    reviews = pr_data.get("reviews") or []
    review_summary = tr["reviews_n"].format(n=len(reviews), reviews=_pl(lang, "review", len(reviews))) if reviews else tr["no_reviews"]
    state_label = state or tr["state_open"]

    return {
        "version": 2,
        "lang": lang,
        "title": f"PR #{num} · {pr_title[:48]}",
        "state": {"tab": "checks"},
        "root": "root",
        "elements": {
            "root": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["top", "metrics", "tabs", "foot"]},
            "top": {"type": "Topbar", "props": {"bracket": f"PR #{num} · {pr_title[:40]}", "provenance": f"{state_label} · {review_summary}", "provenanceKind": "fact"}},
            "metrics": {"type": "Grid", "props": {"columns": 4, "gap": "sm"}, "children": ["m_checks", "m_files", "m_add", "m_del"]},
            "m_checks": {"type": "Metric", "props": {"label": tr["checks_ok"], "value": f"{passed}/{total_checks}", "accent": True}},
            "m_files": {"type": "Metric", "props": {"label": tr["files"], "value": str(changed)}},
            "m_add": {"type": "Metric", "props": {"label": tr["added"], "value": f"+{additions}"}},
            "m_del": {"type": "Metric", "props": {"label": tr["removed"], "value": f"-{deletions}"}},
            "tabs": {
                "type": "Tabs",
                "props": {
                    "bind": "tab",
                    "tabs": [
                        {"id": "checks", "label": f"{tr['tab_checks']} · {passed}/{total_checks}", "bracket": f"PR #{num} · {tr['br_checks']}", "child": "tbl_checks"},
                        {"id": "files", "label": f"{tr['tab_files']} · {changed}", "bracket": f"PR #{num} · {tr['br_files']}", "child": "tbl_files"},
                    ],
                },
            },
            "tbl_checks": {
                "type": "Table",
                "props": {
                    "columns": [tr["col_check"], tr["col_state"], tr["col_result"]],
                    "align": ["left", "right", "right"],
                    "rows": check_rows or [[tr["no_checks"], "-", "-"]],
                    "total": [tr["total"], tr["checks_ok_total"].format(p=passed, t=total_checks), state_label],
                    "sortable": True,
                    "filterable": True,
                },
            },
            "tbl_files": {
                "type": "Table",
                "props": {
                    "columns": [tr["col_file"], "+", "-"],
                    "align": ["left", "right", "right"],
                    "rows": file_rows or [[tr["no_files"], "0", "0"]],
                    "total": [f"{tr['total']} ({changed})", f"+{additions}", f"-{deletions}"],
                    "sortable": True,
                    "filterable": True,
                },
            },
            "foot": {"type": "Text", "props": {"variant": "caption", "text": tr["src_pr"].format(num=num, a=additions, d=deletions)}},
        },
    }


def _normalize_git_path(path: str) -> str:
    clean = path.strip()
    if "{" in clean and "=>" in clean:
        clean = re.sub(r"\{[^{}]*=>\s*([^{}]*)\}", r"\1", clean)
    elif " => " in clean:
        clean = clean.split(" => ")[-1].strip()
    return re.sub(r"/+", "/", clean).strip("/")


def _area_key(path: str) -> str:
    parts = [p for p in _normalize_git_path(path).split("/") if p]
    if len(parts) <= 1:
        return "(root)"
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


def _parse_numstat_line(line: str) -> tuple[str, int, int] | None:
    parts = line.split("\t", 2)
    if len(parts) != 3:
        return None
    add_s, del_s, path = parts
    if (add_s != "-" and not add_s.isdigit()) or (del_s != "-" and not del_s.isdigit()):
        return None
    return path, (0 if add_s == "-" else int(add_s)), (0 if del_s == "-" else int(del_s))


def _parse_recap_record(chunk: str) -> dict[str, Any] | None:
    lines = [ln for ln in chunk.split("\n") if ln.strip()]
    if not lines:
        return None
    header = lines[0].split("\x1f", 3)
    if len(header) < 4:
        return None
    sha, date_s, author, subject = header[0], header[1], header[2], header[3].replace("\r", " ")
    add_n = del_n = 0
    files: list[tuple[str, int, int]] = []
    for ln in lines[1:]:
        parsed = _parse_numstat_line(ln)
        if parsed is None:
            continue
        path, a, d = parsed
        add_n += a
        del_n += d
        files.append((path, a, d))
    return {"sha": sha, "date": date_s, "author": author[:24], "subject": subject[:72], "add": add_n, "del": del_n, "files": files}


def _build_area_matrix_rows(area_stats: dict[str, dict[str, Any]], lang: str = "en") -> list[dict[str, Any]]:
    tr = LABELS[lang]
    ranked = sorted(area_stats.items(), key=lambda kv: (kv[1]["add"] + kv[1]["del"], len(kv[1]["files"])), reverse=True)[:MAX_AREA_ROWS]
    if not ranked:
        return [{"label": tr["no_files_changed"], "value": 0, "text": "0 / 0"}]
    peak = max(1, max(v["add"] + v["del"] for _, v in ranked))
    rows: list[dict[str, Any]] = []
    for area, st in ranked:
        churn = st["add"] + st["del"]
        score = max(1, round((churn / peak) * 10)) if churn > 0 else 0
        rows.append({"label": area[:28], "value": score, "text": f"+{st['add']} / -{st['del']} ({tr['area_files'].format(n=len(st['files']))})"})
    return rows


def build_recap_spec(raw_log: str, title: str, scope_label: str, lang: str = "en") -> dict[str, Any]:
    tr = LABELS[lang]
    commits = [rec for chunk in raw_log.split("\x1e") if (rec := _parse_recap_record(chunk)) is not None]
    total_add = sum(c["add"] for c in commits)
    total_del = sum(c["del"] for c in commits)
    unique_files: set[str] = set()
    area_stats: dict[str, dict[str, Any]] = {}
    for c in commits:
        for path, a, d in c["files"]:
            unique_files.add(path)
            st = area_stats.setdefault(_area_key(path), {"add": 0, "del": 0, "files": set()})
            st["add"] += a
            st["del"] += d
            st["files"].add(path)

    commit_rows = [
        [c["sha"], c["date"], c["author"], c["subject"], f"+{c['add']} / -{c['del']}"]
        for c in commits[:MAX_TABLE_ROWS]
    ] or [["-", "-", "-", tr["no_commits"], "0"]]
    if len(commits) > MAX_TABLE_ROWS:
        extra = len(commits) - MAX_TABLE_ROWS
        commit_rows.append(["…", "", "", tr["more_commits"].format(n=extra, word=_pw(lang, "commit", extra), commits=_pl(lang, "commit", extra)), ""])

    return {
        "version": 2,
        "lang": lang,
        "title": title,
        "state": {"tab": "commits"},
        "root": "root",
        "elements": {
            "root": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["top", "metrics", "tabs", "foot"]},
            "top": {"type": "Topbar", "props": {"bracket": title, "provenance": f"git log · {scope_label}", "provenanceKind": "fact"}},
            "metrics": {"type": "Grid", "props": {"columns": 4, "gap": "sm"}, "children": ["m_commits", "m_files", "m_add", "m_del"]},
            "m_commits": {"type": "Metric", "props": {"label": tr["commits"], "value": str(len(commits)), "accent": True}},
            "m_files": {"type": "Metric", "props": {"label": tr["files_touched"], "value": str(len(unique_files))}},
            "m_add": {"type": "Metric", "props": {"label": tr["added"], "value": f"+{total_add}"}},
            "m_del": {"type": "Metric", "props": {"label": tr["removed"], "value": f"-{total_del}"}},
            "tabs": {
                "type": "Tabs",
                "props": {
                    "bind": "tab",
                    "tabs": [
                        {"id": "commits", "label": f"{tr['tab_commits']} · {len(commits)}", "bracket": tr["br_commits"], "child": "tbl_commits"},
                        {"id": "areas", "label": f"{tr['tab_areas']} · {len(area_stats)}", "bracket": tr["br_areas"], "child": "mat_areas"},
                    ],
                },
            },
            "tbl_commits": {
                "type": "Table",
                "props": {
                    "columns": [tr["col_hash"], tr["col_date"], tr["col_author"], tr["col_subject"], tr["col_churn"]],
                    "align": ["left", "left", "left", "left", "right"],
                    "rows": commit_rows,
                    "total": [f"{tr['total']} ({len(commits)})", "", "", tr["files_n"].format(files=_pl(lang, "file", len(unique_files))), f"+{total_add} / -{total_del}"],
                    "sortable": True,
                    "filterable": True,
                },
            },
            "mat_areas": {"type": "Matrix", "props": {"rows": _build_area_matrix_rows(area_stats, lang)}},
            "foot": {"type": "Text", "props": {"variant": "caption", "text": tr["src_recap"].format(scope=scope_label, commits=_pl(lang, "commit", len(commits)))}},
        },
    }


def _validate_ref_token(value: str, label: str) -> str:
    if not value or value.startswith("-"):
        raise ValueError(f"{label} cannot start with '-': {value}")
    if any(seg.startswith("-") for seg in re.split(r"\.{2,3}", value)):
        raise ValueError(f"{label} cannot contain flag-like segment: {value}")
    return value


def emit(spec: dict[str, Any], render: bool, out_path: str | None) -> int:
    payload = json.dumps(spec, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    parsed = parse_json_strict(payload.encode("utf-8"))
    if render:
        print(write_output_atomic(build_html(parsed), out_path))
        return 0
    validate_spec(parsed)
    if out_path is None:
        sys.stdout.write(payload)
    else:
        print(write_output_atomic(payload, out_path))
    return 0


def _handle_diff(args: argparse.Namespace) -> int:
    ref = _validate_ref_token(args.range, "diff range")
    output = run_cmd(
        [
            "git", "-c", "core.quotePath=false", "diff", "--no-color", "--no-ext-diff",
            "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "--numstat", "--patch", "--unified=0", ref, "--",
        ],
        cwd=args.repo,
    )
    # Git quotes newlines in numstat paths and separates numstat from the patch with a blank line.
    numstat, separator, patch = output.partition("\n\n")
    # A merge can have first-parent stats but no combined patch or separator.
    if output and not separator:
        if not output.endswith("\n"):
            raise RuntimeError("unexpected git diff output: incomplete numstat")
        numstat = output[:-1]
    if output and not numstat:
        raise RuntimeError("unexpected git diff output: missing numstat")
    title = args.title or f"{LABELS[args.lang]['diff_prefix']} · {ref}"
    return emit(build_diff_spec(numstat, patch, title, ref, lang=args.lang), args.render, args.out)


def _handle_pr(args: argparse.Namespace) -> int:
    if args.number:
        _validate_ref_token(str(args.number), "PR identifier")
    fields = "number,title,url,state,headRefName,baseRefName,additions,deletions,changedFiles,statusCheckRollup,reviews,files"
    cmd = ["gh", "pr", "view"]
    if args.number:
        cmd.append(str(args.number))
    if args.repo:
        cmd.extend(["--repo", args.repo])
    cmd.extend(["--json", fields])
    parsed = json.loads(run_cmd(cmd))
    if isinstance(parsed, dict):
        return emit(build_pr_spec(parsed, lang=args.lang), args.render, args.out)
    raise RuntimeError("gh pr view returned non-object JSON")


def _handle_recap(args: argparse.Namespace) -> int:
    if not (1 <= args.limit <= MAX_RECAP_COMMITS):
        raise ValueError(f"--limit must be in 1..{MAX_RECAP_COMMITS}")
    if not (1 <= args.days <= MAX_RECAP_DAYS):
        raise ValueError(f"--days must be in 1..{MAX_RECAP_DAYS}")
    tr = LABELS[args.lang]
    cmd = [
        "git",
        "-c",
        "core.quotePath=false",
        "log",
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
        "--no-merges",
        "--numstat",
        "--format=%x1e%h%x1f%ad%x1f%an%x1f%s",
        "--date=short",
        "-n",
        str(args.limit),
    ]
    if args.since:
        ref = _validate_ref_token(args.since, "--since ref")
        rev_range = ref if ".." in ref else f"{ref}..HEAD"
        cmd.append(rev_range)
        scope_label = tr["since_scope"].format(ref=ref)
    else:
        cmd.append(f"--since={args.days} days ago")
        scope_label = tr["days_scope"].format(d=args.days)
    cmd.append("--")
    raw_log = run_cmd(cmd, cwd=args.repo)
    title = args.title or f"{tr['recap_prefix']} · {scope_label}"
    return emit(build_recap_spec(raw_log, title, scope_label, lang=args.lang), args.render, args.out)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="inset-extract", description="Turn Git or GitHub data into Inset JSON or HTML.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_diff = sub.add_parser("diff", help="Extract git diff summary and hunks (v2)")
    p_diff.add_argument("range", nargs="?", default="HEAD", help="Git diff range (default: HEAD)")
    p_diff.add_argument("--repo", help="Repository directory (default: cwd)")
    p_diff.add_argument("--title", help="Custom bracket title")
    p_diff.add_argument("--lang", choices=("en", "ru"), default="en", help="UI label language (default: en)")
    p_diff.add_argument("--render", action="store_true", help="Pipe directly into Inset")
    p_diff.add_argument("--out", "-o", help="Output JSON or HTML path")

    p_pr = sub.add_parser("pr", help="Extract GitHub PR checks and files via gh (v2)")
    p_pr.add_argument("number", nargs="?", help="PR number or URL (default: current branch PR)")
    p_pr.add_argument("--repo", help="GitHub repository (owner/name)")
    p_pr.add_argument("--lang", choices=("en", "ru"), default="en", help="UI label language (default: en)")
    p_pr.add_argument("--render", action="store_true", help="Pipe directly into Inset")
    p_pr.add_argument("--out", "-o", help="Output JSON or HTML path")

    p_recap = sub.add_parser("recap", help="Extract git history recap into a v2 Intelligent UI spec")
    p_recap.add_argument("--since", help="Base git ref or rev range (e.g. main or HEAD~5)")
    p_recap.add_argument("--days", type=int, default=14, help="Lookback window in days when --since is omitted (default: 14)")
    p_recap.add_argument("--limit", type=int, default=30, help="Max commits to include (default: 30)")
    p_recap.add_argument("--repo", help="Repository directory (default: cwd)")
    p_recap.add_argument("--title", help="Custom bracket title")
    p_recap.add_argument("--lang", choices=("en", "ru"), default="en", help="UI label language (default: en)")
    p_recap.add_argument("--render", action="store_true", help="Pipe directly into Inset")
    p_recap.add_argument("--out", "-o", help="Output JSON or HTML path")
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    handlers = {"diff": _handle_diff, "pr": _handle_pr, "recap": _handle_recap}
    try:
        return handlers[args.cmd](args)
    except IuiError as exc:
        sys.stderr.write(exc.to_json() + "\n")
        return 2
    except (RuntimeError, ValueError, OSError) as exc:
        sys.stderr.write(f"inset-extract: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

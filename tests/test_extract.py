"""Tests for bin/inset-extract."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "inset-extract"
RENDER_BIN = ROOT / "bin" / "inset"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.fixtures import assert_exported_html


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }


def _init_sample_repo(repo: Path) -> None:
    repo.mkdir()
    env = _git_env()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=env)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "-m", "feat: initial app"], cwd=repo, check=True, env=env)

    (repo / "docs").mkdir()
    (repo / "docs" / "guide.md").write_text("# Guide\nline 2\nline 3\n", encoding="utf-8")
    (repo / "src" / "app.py").write_text("x = 1\ny = 42\nz = 3\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, env=env)
    subprocess.run(["git", "commit", "-q", "-m", "docs: add guide and tune app"], cwd=repo, check=True, env=env)


def _fake_git(tmp: Path, payload: bytes, *, failure: str = "") -> tuple[dict[str, str], Path]:
    git = tmp / "git"
    calls = tmp / "git-calls"
    git.write_text(
        "#!/usr/bin/env python3\nimport json, sys\nfrom pathlib import Path\n"
        f"with Path({str(calls)!r}).open('a') as log:\n"
        "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"sys.stdout.buffer.write({payload!r})\n"
        "sys.stdout.buffer.flush()\n"
        f"if {failure!r}: sys.exit({failure!r})\n",
        encoding="utf-8",
    )
    git.chmod(git.stat().st_mode | stat.S_IXUSR)
    return {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}"}, calls


class InsetExtractTest(unittest.TestCase):
    def test_extract_never_resolves_git_relative_to_the_repo(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            repo = Path(work) / "project"
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
            for folder in (repo, repo / "bin", repo / "node_modules" / ".bin"):
                folder.mkdir(parents=True, exist_ok=True)
                helper = folder / "git"
                helper.write_text("#!/bin/sh\nexit 16\n", encoding="utf-8")
                helper.chmod(0o700)
            for entry in ("", ".", "./bin", str(repo), str(repo / "node_modules" / ".bin")):
                with self.subTest(entry=entry):
                    env = {**_git_env(), "PATH": entry + os.pathsep + os.environ["PATH"]}
                    res = subprocess.run(
                        [str(BIN), "diff", "HEAD", "--repo", str(repo)], capture_output=True, env=env, check=False,
                    )
                    self.assertEqual(res.returncode, 0, res.stderr)
                    rows = json.loads(res.stdout)["elements"]["tbl_files"]["props"]["rows"]
                    self.assertEqual(rows[0][0], "src/app.py")

    def test_extracted_documents_meet_the_renderer_limit_even_in_json_mode(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            gh = root / "gh"
            gh.write_text(
                "#!/usr/bin/env python3\nimport json\n"
                "print(json.dumps({'number':42,'files':[{'path':'x'*(512*1024)}]}))\n", encoding="utf-8",
            )
            gh.chmod(0o700)
            out = root / "report"
            env = {**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]}
            for args in ([], ["--render"]):
                with self.subTest(args=args):
                    out.write_text("unchanged", encoding="utf-8")
                    res = subprocess.run(
                        [str(BIN), "pr", "42", "-o", str(out), *args], env=env, capture_output=True, check=False,
                    )
                    self.assertEqual(res.returncode, 2)
                    self.assertIn(b"LIMIT_EXCEEDED", res.stderr)
                    self.assertEqual(out.read_text(encoding="utf-8"), "unchanged")

    def test_diff_extract_and_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("x = 1\ny = 99\nz = 3\nw = 4\n", encoding="utf-8")

            res_json = subprocess.run(
                [str(BIN), "diff", "HEAD", "--repo", str(repo)],
                text=True,
                capture_output=True,
                check=True,
            )
            spec = json.loads(res_json.stdout)
            self.assertEqual(spec["version"], 2)
            self.assertEqual(spec["lang"], "en")
            self.assertEqual(spec["elements"]["top"]["props"]["provenanceKind"], "fact")
            self.assertEqual(spec["elements"]["tbl_files"]["props"]["rows"][0][0], "src/app.py")
            self.assertEqual(spec["elements"]["tbl_files"]["props"]["total"], ["Total (1)", "+2", "-1", "+1"])
            val = subprocess.run([str(RENDER_BIN), "--validate-only"], input=res_json.stdout, text=True, capture_output=True, check=False)
            self.assertEqual(val.returncode, 0, f"diff v2 spec failed validation: {val.stderr}")

            out_html = Path(tmp) / "diff.html"
            res_html = subprocess.run(
                [str(BIN), "diff", "HEAD", "--repo", str(repo), "--render", "--out", str(out_html)],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(Path(res_html.stdout.strip()), out_html.resolve())
            body = out_html.read_text(encoding="utf-8")
            self.assertIn("src/app.py", body)
            self.assertIn('<html lang="en">', body)
            assert_exported_html(self, body, mode="standalone")

    def test_module_entrypoint_matches_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("x = 1\ny = 5\n", encoding="utf-8")
            cli = subprocess.run([str(BIN), "diff", "HEAD", "--repo", str(repo)], text=True, capture_output=True, check=True)
            mod = subprocess.run(
                [sys.executable, "-m", "inset.extract", "diff", "HEAD", "--repo", str(repo)],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(json.loads(mod.stdout), json.loads(cli.stdout))

    def test_diff_reads_one_git_frame_and_caps_both_previews(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            removed = [f"old {n}" for n in range(13)]
            added = [f"new {n}" for n in range(13)]
            patch = "--- a/app.py\n+++ b/app.py\n" + "".join(f"-{line}\n" for line in removed)
            patch += "\n" + "".join(f"+{line}\n" for line in added)
            env, calls = _fake_git(Path(tmp), f"13\t13\tapp.py\n\n{patch}".encode())
            res = subprocess.run([str(BIN), "diff", "HEAD"], capture_output=True, check=True, env=env)
            elements = json.loads(res.stdout)["elements"]
            self.assertEqual(elements["tbl_files"]["props"]["rows"], [["app.py", "+13", "-13", "0"]])
            preview = elements["diff_view"]["props"]
            self.assertEqual(preview["before"]["lines"], [f"app.py: {line}" for line in removed[:12]])
            self.assertEqual(preview["after"]["lines"], [f"app.py: {line}" for line in added[:12]])
            self.assertEqual(
                [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines()],
                [[
                    "-c", "core.quotePath=false", "diff", "--no-color", "--no-ext-diff",
                    "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "--numstat", "--patch", "--unified=0", "HEAD", "--",
                ]],
            )

    def test_diff_is_independent_of_color_and_external_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            subprocess.run(["git", "config", "color.ui", "always"], cwd=repo, env=_git_env(), check=True)
            (repo / "src" / "app.py").write_text("x = 5\n", encoding="utf-8")
            for option in ("diff.noPrefix", "diff.mnemonicPrefix"):
                with self.subTest(option=option):
                    env = {
                        **_git_env(), "GIT_EXTERNAL_DIFF": "false", "GIT_CONFIG_COUNT": "1",
                        "GIT_CONFIG_KEY_0": option, "GIT_CONFIG_VALUE_0": "true",
                    }
                    result = subprocess.run(
                        [str(BIN), "diff", "HEAD", "--repo", str(repo)], env=env, capture_output=True, check=True,
                    )
                    preview = json.loads(result.stdout)["elements"]["diff_view"]["props"]
                    self.assertEqual(preview["after"]["lines"], ["app.py: x = 5"])

    def test_diff_preserves_numstat_when_merge_has_no_combined_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            # The merge takes the second parent's tree unchanged.
            merge = subprocess.check_output(
                ["git", "commit-tree", "HEAD^{tree}", "-p", "HEAD^", "-p", "HEAD", "-m", "merge"],
                cwd=repo, env=_git_env(), text=True,
            ).strip()
            result = subprocess.check_output(
                [str(BIN), "diff", f"{merge}^!", "--repo", str(repo)], env=_git_env(),
            )
            elements = json.loads(result)["elements"]
            self.assertEqual(len(elements["tbl_files"]["props"]["rows"]), 2)
            self.assertEqual(elements["diff_view"]["props"]["after"]["lines"], ["(no added lines)"])

    def test_diff_rejects_malformed_git_frame(self) -> None:
        for payload in (
            b"1\t1\tapp.py", b"1\t1\tapp.py\n+patch\n", b"1\t1\tapp.py\r\n\r\n", b"\n\n+orphaned patch\n",
            b"not stats\n\n+patch\n", b"1\t1\tapp.py\nbad\n\n+patch\n", b"-\t2\tapp.py\n\n+patch\n",
        ):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as tmp:
                env, _ = _fake_git(Path(tmp), payload)
                res = subprocess.run([str(BIN), "diff", "HEAD"], text=True, capture_output=True, check=False, env=env)
                self.assertEqual(res.returncode, 1)
                self.assertEqual(res.stdout, "")
                self.assertIn("unexpected git diff output", res.stderr)

    def test_diff_preserves_quoted_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("first\n", encoding="utf-8")
            old_path = repo / "docs" / "guide.md"
            old_path.rename(repo / "docs" / "новый\nфайл.md")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, env=_git_env())
            env = {**_git_env(), "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "diff.renames", "GIT_CONFIG_VALUE_0": "true"}
            cmd = [str(BIN), "diff", "HEAD", "--repo", str(repo)]
            res = subprocess.run(cmd, capture_output=True, check=True, env=env)
            rows = json.loads(res.stdout)["elements"]["tbl_files"]["props"]["rows"]
            self.assertEqual(
                rows,
                [
                    ['docs/guide.md => "docs/новый\\nфайл.md"', "+0", "-0", "0"],
                    ["src/app.py", "+1", "-3", "-2"],
                ],
            )

    def test_diff_preserves_statistics_without_a_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env, _ = _fake_git(Path(tmp), b"1\t3\tsrc/app.py\n")
            result = subprocess.run([str(BIN), "diff", "HEAD"], capture_output=True, check=True, env=env)
            elements = json.loads(result.stdout)["elements"]
            self.assertEqual(elements["tbl_files"]["props"]["rows"], [["src/app.py", "+1", "-3", "-2"]])
            self.assertEqual(elements["diff_view"]["props"]["before"]["lines"], ["(no removed lines)"])
            self.assertEqual(elements["diff_view"]["props"]["after"]["lines"], ["(no added lines)"])

    def test_diff_discards_a_complete_preview_on_late_git_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            patch = "".join(f"-old {n}\n+new {n}\n" for n in range(13))
            payload = f"13\t13\tsrc/app.py\n\n--- a/src/app.py\n+++ b/src/app.py\n{patch}".encode()
            env, _ = _fake_git(Path(tmp), payload, failure="late diff failure")
            target = Path(tmp) / "existing.html"
            target.write_text("untouched", encoding="utf-8")
            result = subprocess.run(
                [str(BIN), "diff", "HEAD", "--render", "-o", str(target)],
                text=True, capture_output=True, check=False, env=env,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("late diff failure", result.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), "untouched")

    def test_recap_v2_extract_validate_and_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)

            res_json = subprocess.run(
                [str(BIN), "recap", "--days", "30", "--repo", str(repo)],
                text=True,
                capture_output=True,
                check=True,
            )
            spec = json.loads(res_json.stdout)
            self.assertEqual(spec["version"], 2)
            self.assertEqual(spec["elements"]["top"]["props"]["provenanceKind"], "fact")
            self.assertEqual(spec["elements"]["m_commits"]["props"]["value"], "2")

            val = subprocess.run(
                [str(RENDER_BIN), "--validate-only"],
                input=res_json.stdout,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(val.returncode, 0, f"recap v2 spec failed validation: {val.stderr}")

            out_html = Path(tmp) / "recap.html"
            res_html = subprocess.run(
                [str(BIN), "recap", "--since", "HEAD~1", "--repo", str(repo), "--render", "--out", str(out_html)],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(Path(res_html.stdout.strip()), out_html.resolve())
            body = out_html.read_text(encoding="utf-8")
            self.assertIn("docs: add guide and tune app", body)
            assert_exported_html(self, body, mode="standalone")

    def test_recap_handles_renames_cyrillic_and_weird_subjects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            env = _git_env()

            (repo / "docs" / "olddir").mkdir(parents=True)
            (repo / "docs" / "olddir" / "guide.md").write_text("a\nb\nc\n", encoding="utf-8")
            (repo / "src" / "sub").mkdir(parents=True)
            (repo / "src" / "sub" / "old.py").write_text("p = 1\n", encoding="utf-8")
            (repo / "docs" / "привет.md").write_text("привет\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, env=env)
            subprocess.run(["git", "commit", "-q", "-m", "feat: add nested & cyrillic"], cwd=repo, check=True, env=env)

            (repo / "docs" / "newdir").mkdir(parents=True)
            (repo / "docs" / "olddir" / "guide.md").rename(repo / "docs" / "newdir" / "guide.md")
            (repo / "src" / "sub" / "old.py").rename(repo / "src" / "sub" / "new.py")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, env=env)
            subprocess.run(
                ["git", "commit", "-q", "-m", "weird\rfoo\tbar\tbaz subject"],
                cwd=repo,
                check=True,
                env=env,
            )

            res = subprocess.run(
                [str(BIN), "recap", "--days", "30", "--repo", str(repo)],
                text=True,
                capture_output=True,
                check=True,
            )
            spec = json.loads(res.stdout)
            areas = {r["label"] for r in spec["elements"]["mat_areas"]["props"]["rows"]}
            self.assertIn("docs/newdir", areas)
            self.assertIn("src/sub", areas)
            self.assertIn("docs", areas)
            self.assertTrue(all("}" not in a and '"' not in a for a in areas), f"bad areas: {areas}")
            subjects = [row[3] for row in spec["elements"]["tbl_commits"]["props"]["rows"]]
            self.assertTrue(any("weird foo\tbar\tbaz subject" in s for s in subjects), f"subjects: {subjects}")
            tabs = spec["elements"]["tabs"]["props"]["tabs"]
            self.assertEqual([t["bracket"] for t in tabs], ["COMMITS", "AREAS"])

    def test_rejects_flag_injection(self) -> None:
        for args in (
            ["diff", "--", "--output=/tmp/bad"],
            ["pr", "--", "--evil"],
            ["recap", "--since=--evil"],
            ["recap", "--since=main..--evil"],
            ["recap", "--since=main...--evil"],
        ):
            res = subprocess.run([str(BIN), *args], text=True, capture_output=True, check=False)
            self.assertNotEqual(res.returncode, 0, f"should reject {args}")
            self.assertIn("cannot", res.stderr)

    def test_empty_out_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            res = subprocess.run(
                [str(BIN), "recap", "--repo", str(repo), "--out", ""],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(res.returncode, 1)

    def test_json_out_rejects_symlink_and_writes_0600_atomic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            secret = Path(tmp) / "secret.txt"
            secret.write_text("KEEP", encoding="utf-8")
            link = Path(tmp) / "out.json"
            link.symlink_to(secret)

            bad = subprocess.run(
                [str(BIN), "recap", "--repo", str(repo), "--out", str(link)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertEqual(secret.read_text(encoding="utf-8"), "KEEP")

            good_out = Path(tmp) / "recap.json"
            good = subprocess.run(
                [str(BIN), "recap", "--repo", str(repo), "--out", str(good_out)],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(Path(good.stdout.strip()), good_out.resolve())
            mode = stat.S_IMODE(os.lstat(good_out).st_mode)
            self.assertEqual(mode, 0o600)

    def test_pr_extract_and_render_with_mock_gh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "bin"
            fake_bin.mkdir()
            args_log = Path(tmp) / "gh-args.txt"
            gh = fake_bin / "gh"
            mock_payload = {
                "number": 42,
                "title": "Tighten routing",
                "state": "OPEN",
                "additions": 10,
                "deletions": 2,
                "changedFiles": 1,
                "statusCheckRollup": [
                    {"name": "ci / test", "status": "COMPLETED", "conclusion": "SUCCESS"},
                    {"name": "ci / lint", "status": "IN_PROGRESS", "conclusion": ""},
                ],
                "reviews": [{"state": "APPROVED"}],
                "files": [{"path": "rules.md", "additions": 10, "deletions": 2}],
            }
            gh.write_text(
                f"#!/usr/bin/env python3\nimport json, sys\nfrom pathlib import Path\n"
                f"Path({json.dumps(str(args_log))}).write_text(' '.join(sys.argv[1:]))\n"
                f"print({json.dumps(json.dumps(mock_payload))})\n",
                encoding="utf-8",
            )
            gh.chmod(gh.stat().st_mode | stat.S_IXUSR)

            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}
            res_json = subprocess.run(
                [str(BIN), "pr", "42", "--repo", "example/demo-repo"],
                text=True,
                capture_output=True,
                check=True,
                env=env,
            )
            pr_spec = json.loads(res_json.stdout)
            self.assertEqual(pr_spec["version"], 2)
            self.assertEqual(pr_spec["elements"]["top"]["props"]["provenanceKind"], "fact")
            val = subprocess.run([str(RENDER_BIN), "--validate-only"], input=res_json.stdout, text=True, capture_output=True, check=False)
            self.assertEqual(val.returncode, 0, f"pr v2 spec failed validation: {val.stderr}")

            out_html = Path(tmp) / "pr.html"
            res = subprocess.run(
                [str(BIN), "pr", "42", "--repo", "example/demo-repo", "--render", "--out", str(out_html)],
                text=True,
                capture_output=True,
                check=True,
                env=env,
            )
            self.assertEqual(Path(res.stdout.strip()), out_html.resolve())
            self.assertIn("--repo example/demo-repo", args_log.read_text(encoding="utf-8"))
            body = out_html.read_text(encoding="utf-8")
            self.assertIn("PR #42", body)
            self.assertIn("ci / test", body)
            self.assertIn("rules.md", body)
            assert_exported_html(self, body, mode="standalone")

    def test_v2_edge_cases_empty_diff_binary_and_empty_pr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)

            empty = subprocess.run([str(BIN), "diff", "HEAD", "--repo", str(repo)], text=True, capture_output=True, check=True)
            val_empty = subprocess.run([str(RENDER_BIN), "--validate-only"], input=empty.stdout, text=True, capture_output=True, check=False)
            self.assertEqual(val_empty.returncode, 0, val_empty.stderr)

            (repo / "blob.bin").write_bytes(b"\x00\x01\x02\xff\xfe")
            subprocess.run(["git", "add", "blob.bin"], cwd=repo, check=True, env=_git_env())
            bin_diff = subprocess.run([str(BIN), "diff", "HEAD", "--repo", str(repo)], text=True, capture_output=True, check=True)
            self.assertIn("binary", bin_diff.stdout)
            val_bin = subprocess.run([str(RENDER_BIN), "--validate-only"], input=bin_diff.stdout, text=True, capture_output=True, check=False)
            self.assertEqual(val_bin.returncode, 0, val_bin.stderr)

            fake_bin = Path(tmp) / "bin"
            fake_bin.mkdir()
            gh = fake_bin / "gh"
            empty_pr = {"number": 7, "title": "Empty PR", "state": "OPEN", "additions": 0, "deletions": 0, "changedFiles": 0, "statusCheckRollup": [], "reviews": [], "files": []}
            gh.write_text(f"#!/usr/bin/env python3\nimport json\nprint({json.dumps(json.dumps(empty_pr))})\n", encoding="utf-8")
            gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}
            pr_res = subprocess.run([str(BIN), "pr", "7"], text=True, capture_output=True, check=True, env=env)
            val_pr = subprocess.run([str(RENDER_BIN), "--validate-only"], input=pr_res.stdout, text=True, capture_output=True, check=False)
            self.assertEqual(val_pr.returncode, 0, val_pr.stderr)

    def test_lang_ru_localization_all_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("x = 1\ny = 77\n", encoding="utf-8")

            diff_ru = subprocess.run(
                [str(BIN), "diff", "HEAD", "--lang", "ru", "--repo", str(repo)],
                text=True,
                capture_output=True,
                check=True,
            )
            diff_spec = json.loads(diff_ru.stdout)
            self.assertEqual(diff_spec["lang"], "ru")
            self.assertEqual(diff_spec["elements"]["m_files"]["props"]["label"], "Файлы")
            self.assertEqual(diff_spec["elements"]["tbl_files"]["props"]["columns"][0], "Файл")
            self.assertEqual(diff_spec["elements"]["tabs"]["props"]["tabs"][1]["bracket"], "БЫЛО / СТАЛО")
            self.assertIn("+1 строка в 1 файле", diff_spec["elements"]["diff_view"]["props"]["after"]["caption"])
            self.assertIn("Источник: git diff HEAD · 1 файл", diff_spec["elements"]["foot"]["props"]["text"])
            self.assertEqual(subprocess.run([str(RENDER_BIN), "--validate-only"], input=diff_ru.stdout, text=True, capture_output=True, check=False).returncode, 0)

            recap_ru = subprocess.run(
                [str(BIN), "recap", "--since", "HEAD..HEAD", "--lang", "ru", "--repo", str(repo)],
                text=True,
                capture_output=True,
                check=True,
            )
            recap_spec = json.loads(recap_ru.stdout)
            self.assertEqual(recap_spec["lang"], "ru")
            self.assertEqual(recap_spec["elements"]["m_commits"]["props"]["label"], "Коммиты")
            self.assertEqual(recap_spec["elements"]["tabs"]["props"]["tabs"][1]["bracket"], "ОБЛАСТИ")
            self.assertEqual(recap_spec["elements"]["mat_areas"]["props"]["rows"][0]["label"], "(изменённых файлов нет)")
            self.assertEqual(subprocess.run([str(RENDER_BIN), "--validate-only"], input=recap_ru.stdout, text=True, capture_output=True, check=False).returncode, 0)

            fake_bin = Path(tmp) / "bin"
            fake_bin.mkdir()
            gh = fake_bin / "gh"
            pr_payload = {
                "number": 9,
                "title": "RU PR",
                "state": "",
                "additions": 3,
                "deletions": 1,
                "changedFiles": 1,
                "statusCheckRollup": [{"name": "ci", "status": "COMPLETED", "conclusion": "SUCCESS"}],
                "reviews": [],
                "files": [{"path": "a.py", "additions": 3, "deletions": 1}],
            }
            gh.write_text(f"#!/usr/bin/env python3\nimport json\nprint({json.dumps(json.dumps(pr_payload))})\n", encoding="utf-8")
            gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}
            pr_ru = subprocess.run([str(BIN), "pr", "9", "--lang", "ru"], text=True, capture_output=True, check=True, env=env)
            pr_spec = json.loads(pr_ru.stdout)
            self.assertEqual(pr_spec["lang"], "ru")
            self.assertEqual(pr_spec["elements"]["m_checks"]["props"]["label"], "Проверки")
            self.assertEqual(pr_spec["elements"]["top"]["props"]["provenance"], "открыт · без ревью")
            self.assertEqual(pr_spec["elements"]["tbl_checks"]["props"]["total"], ["Всего", "1/1 ок", "открыт"])
            self.assertEqual(subprocess.run([str(RENDER_BIN), "--validate-only"], input=pr_ru.stdout, text=True, capture_output=True, check=False).returncode, 0)

    def test_pluralization_overflow_and_reviews_en_ru(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "bin"
            fake_bin.mkdir()
            gh = fake_bin / "gh"
            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            def run_pr(n_files: int, n_checks: int, n_reviews: int, lang: str) -> dict:
                payload = {
                    "number": 10,
                    "title": "Overflow PR",
                    "state": "OPEN",
                    "additions": n_files,
                    "deletions": 0,
                    "changedFiles": n_files,
                    "statusCheckRollup": [{"name": f"c{i}", "status": "COMPLETED", "conclusion": "SUCCESS"} for i in range(n_checks)],
                    "reviews": [{"state": "APPROVED"} for _ in range(n_reviews)],
                    "files": [{"path": f"f{i}.py", "additions": 1, "deletions": 0} for i in range(n_files)],
                }
                gh.write_text(f"#!/usr/bin/env python3\nimport json\nprint({json.dumps(json.dumps(payload))})\n", encoding="utf-8")
                gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
                res = subprocess.run([str(BIN), "pr", "10", "--lang", lang], text=True, capture_output=True, check=True, env=env)
                return json.loads(res.stdout)

            pr_en_1 = run_pr(19, 19, 1, "en")
            self.assertEqual(pr_en_1["elements"]["top"]["props"]["provenance"], "open · 1 review")
            self.assertEqual(pr_en_1["elements"]["tbl_files"]["props"]["rows"][-1][0], "… +1 more file")
            self.assertEqual(pr_en_1["elements"]["tbl_checks"]["props"]["rows"][-1][0], "… +1 more check")

            pr_en_2 = run_pr(20, 20, 2, "en")
            self.assertEqual(pr_en_2["elements"]["top"]["props"]["provenance"], "open · 2 reviews")
            self.assertEqual(pr_en_2["elements"]["tbl_files"]["props"]["rows"][-1][0], "… +2 more files")
            self.assertEqual(pr_en_2["elements"]["tbl_checks"]["props"]["rows"][-1][0], "… +2 more checks")

            for extra, exp_file, exp_chk in (
                (1, "… ещё 1 файл", "… ещё 1 проверка"),
                (2, "… ещё 2 файла", "… ещё 2 проверки"),
                (5, "… ещё 5 файлов", "… ещё 5 проверок"),
                (11, "… ещё 11 файлов", "… ещё 11 проверок"),
                (21, "… ещё 21 файл", "… ещё 21 проверка"),
            ):
                pr_ru = run_pr(18 + extra, 18 + extra, 2, "ru")
                self.assertEqual(pr_ru["elements"]["top"]["props"]["provenance"], "open · 2 ревью")
                self.assertEqual(pr_ru["elements"]["tbl_files"]["props"]["rows"][-1][0], exp_file)
                self.assertEqual(pr_ru["elements"]["tbl_checks"]["props"]["rows"][-1][0], exp_chk)


if __name__ == "__main__":
    unittest.main()

# Inset

Turn a small JSON document into a single interactive HTML file. Drag a corner to see how its inner radius changes, follow a point on a chart, or open a list item without losing your place.

![Inset showing a nested corner with a 16 px outer radius, a 4 px inset and a 12 px inner radius](docs/guide.png)

## Try it

From a checkout, run this with Python 3.9 or newer on macOS or Linux.

```sh
python3 -m inset -i examples/guide.json -o guide.html
```

Open `guide.html` in a browser with JavaScript enabled. Drag a blue handle, then select **Response time** and move along the chart with the arrow keys. On a narrow screen, **Back to list** returns you to the selected row.

The renderer uses the Python standard library. The generated page includes its data, styles and scripts. It works offline without a server, CDN, account or model call.

## Compose a view

Start with what the reader needs to do. In this example, moving a slider changes a storage estimate. The slider writes `photos` to `state` and the metric reads it in a formula. The same document works in the CLI and the Python API.

```json
{
  "version": 2, "lang": "en", "title": "Photo estimate",
  "root": "panel", "state": {"photos": 200},
  "elements": {
    "panel": {"type": "Stack", "props": {"surface": "panel"}, "children": ["heading", "result", "controls"]},
    "heading": {"type": "Topbar", "props": {"bracket": "Space for photos", "provenanceKind": "estimate"}},
    "result": {"type": "Grid", "props": {"columns": 1}, "children": ["size"]},
    "size": {"type": "Metric", "props": {"formula": "photos * 2.5", "unit": " MB"}},
    "controls": {"type": "Grid", "props": {"columns": 1}, "children": ["count"]},
    "count": {"type": "Slider", "props": {"bind": "photos", "label": "Photos", "min": 0, "max": 1000, "step": 10}}
  }
}
```

Save this as `photos.json` and run `python3 -m inset -i photos.json -o photos.html`. At 200 photos the result is 500 MB. Each extra 10 photos adds 25 MB.

| Task | Components |
| --- | --- |
| Arrange a view | Use `Stack` for a row or column, `Grid` for aligned columns, `Topbar` for a heading and `Stage` for a diagram. |
| Navigate or choose | `Tabs` switches views, including a searchable list with `layout: "list"`. `SegmentedControl` sets one value. `PresetBar` can set several at once. |
| Interact | `Slider` adjusts a quantity, `Toggle` switches a flag and `CopyButton` copies text. |
| Explain a result | Use `Metric` for a main result, `FormulaValue` for an inline calculation, `Text` for context and `Badge` for a short label. |
| Compare and explore | `Plot` charts observations or a function. `Table` holds rows, `Matrix` shows scores out of ten and `Diff` pairs two versions. |
| Teach | `Blueprint` draws a sequence or interactive figure. `Flashcard` reveals an answer. |
| Draw on a grid | `PixelIcon` draws a symbol, `PixelNodes` selects a stage, `PixelGrid` shows cells and `PixelCanvas` animates a process. |

Use the existing components for new combinations. Inset includes each required builder once, including those in hidden views. Templates expand into the same components. Version 1 documents with `views` remain supported.

## Common layouts

```sh
echo '{"template":"trend","lang":"en","title":"Response time","unit":"ms","values":[38.45,33.2,null,21.8]}' | python3 -m inset -o trend.html
```

The gap is deliberate. The last point reads **21.8 ms**, down **16.65 ms** from the first observation. Set `lang` to `en` or `ru` for the controls. The default is Russian.

| Example | What to try |
| --- | --- |
| [Trend](examples/trend.json) | Select a day to see the change from the first known value. |
| [List](examples/list.json) | Search observing notes and open a detail pane. |
| [Simulator](examples/simulator.json) | Vary photo count and file size to estimate storage. |
| [Architecture](examples/architecture.json) | Step through the path from input to rendered page. |
| [Compare](examples/compare.json) | Switch between the format comparison and the decision guide. |

The [interactive guide](examples/guide.json) combines charts and drawings in one list. Give each item a `title` and one `detail`. The detail can be text, a chart with `values` and optional `labels`, `unit` and `title`, a drawing with `figure` and optional `params` and `title`, or a sequence of `steps` with optional `formulas`. Each step has a `label` and optional numeric `bars`. Add `summary` or `group` to help readers find a row. Use `provenance` for a source label or `provenanceKind` for a localized `fact`, `estimate` or `sim` label.

### Specialized examples

- [Lab](examples/lab.json) presents one drawing. Drag the handles or change `figure` to `spring` or `ease` and omit `params`.
- [Audit](examples/audit.json) shows a sample keyboard review and a proposed fix.

## Render and validate

```sh
python3 -m inset --list-templates
python3 -m inset --catalog
python3 -m inset --catalog-json
python3 -m inset --validate-only -i examples/simulator.json
python3 -m inset --mode embed -i examples/lab.json -o corner.html
```

- Omit `-i` to read standard input. Omit `-o` to create a temporary HTML file. A successful render prints its path. An explicit output path replaces the existing regular file.
- The standalone page is dark. For version 2, `--mode embed` keeps the outer background transparent and supplies a dark surface on light hosts. The legacy alias `t3` also works.
- `--validate-only` checks the input without writing a file. Invalid specifications exit with status 2 and a JSON error on standard error. Use its `path` and `hint` to locate and repair the field. File and command failures exit with status 1.

### From Python

```python
from pathlib import Path
from inset import build_html, parse_json_strict, write_output_atomic

spec = parse_json_strict(Path("examples/list.json").read_bytes())
page = build_html(spec)
write_output_atomic(page, "notes.html")
```

Use `parse_json_strict` for incoming JSON bytes. It accepts UTF-8 input up to 512 KiB and 32 nesting levels, and rejects duplicate keys and non-finite numbers. Supply your own output path separately from the input. Templates and version 2 documents use a fixed component catalog and a limited formula language.

For interactive formula plots, a linked slider sets the cursor range and step. Without a slider, dragging selects one of 201 positions across the x axis. Inset checks dependent formulas at those positions before rendering. Gaps in a plotted series are allowed.

Clicking a track or choosing a preset updates the result immediately. You can grab a moving thumb or switch tabs again mid-transition. Keyboard changes take effect without waiting for motion. With reduced motion enabled, diagrams can be advanced one step at a time.

## Optional Git reports

Run these commands from the Inset checkout. Replace the sample repository or PR number with your own.

```sh
./bin/inset-extract diff HEAD --repo ../project --render -o changes.html
./bin/inset-extract recap --days 7 --repo ../project --render -o week.html
./bin/inset-extract pr 42 --repo owner/project --render -o review.html
```

Diff and recap read a trusted local Git repository. The commands disable color, external diff helpers and text conversion filters for consistent output. The PR command uses the GitHub CLI (`gh`) and network access. Omit `--render` for JSON, or pass `--lang ru` for Russian labels.

**Review exported data before sharing.** The HTML contains the underlying data, including hidden tabs. Reports can include file names, authors, commit subjects and lines of source code. Inset does not redact secrets.

## Checks

```sh
./scripts/check
```

The tests use Python, Git and Node.js with built-in WebSocket support (Node 22.4+). Browser tests run in a separate headless Chrome or Chromium profile. Set `CHROME_BIN` to select an executable. Without a local browser those tests can skip. CI requires Chrome. The GitHub tests use synthetic responses and need no credentials.

## License

[Apache License 2.0](LICENSE)

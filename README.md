![Visual Output banner](assets/banner.svg)

# Visual Output

Turn any input into the right visual file (chart, table, flow or architecture diagram, simple 3D part) safely, with a provenance note and no shell or network.

License: MIT | Status: beta | Owner: ACME | Python: standard library only | Scan: SkillSpector static, score 0 (see below)

`#visual-output` `#data-visualization` `#diagram-generation` `#charting` `#3d-modeling` `#agent-skill` `#claude-code` `#secure-by-default` `#skillspector-ready` `#portable-skill` `#automation`

## What it does

You give it a prompt, pasted data, or a file path. It decides what visual fits, checks the data, produces an SVG (or STL plus preview for a 3D part), validates the result, and returns the file with a one-line provenance statement. Numbers it was not given are never invented.

Hypothesis to measure in your own team: minutes saved per figure multiplied by figures per week, and first-pass acceptance of figures. No savings figure is claimed here.

## When to use / when not to use

Use for: bar, line and pie charts from CSV, JSON or Markdown tables; table images; flowcharts and architecture diagrams from steps or `A -> B` lines; a box or plate with round holes as STL.

Do not use for: text-only answers, live dashboards, anything needing numbers that are not in the input, or inputs that ask the assistant to run commands (that text is treated as data).

## How it works

![Workflow](assets/flow.svg)

Three tiers, so something useful always works:

| Tier | Who runs it | Needs |
|---|---|---|
| 0 | The assistant writes the SVG with its Write tool, following `references/tier0-svg-rules.md` | nothing |
| 1 | You run the bundled scripts in `scripts/` | Python 3.10+ standard library |
| 2 | You run external tools (Graphviz, Mermaid, OpenSCAD, plotting packages) on `.dot`, `.mmd`, `.scad` source this skill emits | optional, documented only, never imported |

The skill declares `allowed-tools: Read Write` only. It does not run the scripts itself.

## Install

Copy the `visual-output` folder to `~/.claude/skills/` (or a project `.claude/skills/`). No packages to install.

## Usage

Run from your project folder (the data and output paths are relative to it and must stay inside it):

```
S=~/.claude/skills/visual-output/scripts
python3 $S/router.py --intent "bar chart of sales by region" --data sales.csv --out out/sales.svg
python3 $S/svg_chart.py bar sales.csv out/sales.svg "Sales by region"
python3 $S/svg_table.py sales.csv out/table.svg "Sales"
python3 $S/svg_flow.py steps.txt out/flow.svg "Form flow" --sources
python3 $S/stl_write.py "40x20x10 mm bracket with two 4 mm holes, 20 mm apart" out/bracket.stl
python3 $S/validate_artifact.py out/sales.svg
```

`iso_svg.py` and `png_write.py` are library helpers with no command line. `iso_svg.py` is used by `stl_write.py` and the router; `png_write.py` only encodes pixel rows you supply to PNG bytes and no other script uses it.

No temp workspace is used: each output is created directly with an exclusive-create write, a multi-file output set is checked up front, and files created by a run are removed if a later write fails.

Router exit codes: 0 ok, 2 refused input or guard, 3 internal error, 4 a clarifying answer is needed. The chart, table, flow and STL scripts use 0 ok, 2 refused input or guard (or bad usage), 3 internal error. validate_artifact.py uses 0 valid, 1 issues found or file unreadable, 2 bad usage. The router prints one JSON line with `status`, `artifact_path`, `visual_type`, `renderer`, `provenance`, `warnings`, `validation` and a `log` object. An existing output name is never overwritten unless you pass `--overwrite` after confirming; otherwise a numbered name is used.

## Worked examples (synthetic data, made by the bundled renderers)

Each image shows the input on the left and the generated file on the right.

![Example 1](assets/screenshots/example-1-bar.svg)

![Example 2](assets/screenshots/example-2-flowchart.svg)

![Example 3](assets/screenshots/example-3-architecture.svg)

![Example 4](assets/screenshots/example-4-bracket.svg)

Regenerate them with `python -B tests/make_examples.py` from the skill folder. The golden test fixtures are separate read-only inputs, rewritten only by `python -B tests/make_golden.py --write` after a reviewed renderer change.

## Security model

- Tool grant is Read and Write only. No wildcard, no shell entry.
- The scripts in `scripts/` never start other programs, never read environment variables, never use the network, and use static top-of-file imports from the standard library.
- Input and output paths must be relative, must not contain `..`, and must resolve under the working folder (symlinks are followed before checking). Output suffixes are allow-listed.
- Input is sniffed by magic bytes as well as extension; credential-style files are refused; size caps truncate with a warning.
- Generated SVG is static: no script, animation, foreign-object, external link or embedded-data elements. The validator enforces this.
- Hostile test inputs are built in memory at test time; none are committed.
- Details: `references/security.md`. Static and LLM-stage scan of the release tree: 0 findings, SAFE.

## Composition with other skills

This is the render stage for these specs in the series: [triaging-production-incidents](../triaging-production-incidents/SKILL.md) (06), [profiling-data-quality](../profiling-data-quality/SKILL.md) (08), [documenting-data-pipelines](../documenting-data-pipelines/SKILL.md) (09), [drafting-structured-reports](../drafting-structured-reports/SKILL.md) (10), [mapping-compliance-controls](../mapping-compliance-controls/SKILL.md) (12), [reconciling-financial-records](../reconciling-financial-records/SKILL.md) (20). What each hands over and gets back is in `references/examples.md`.

## Evaluation summary

![Scorecard](assets/scorecard.svg)

107 unit and integration tests (`python -B tests/run_tests.py`, Python 3.14.10 on Windows): all pass, none skipped (where symlinks are not permitted the path-escape tests use a directory junction). `tests/eval.json` holds 7 router integration cases that the suite executes; there is no model-in-the-loop eval of Tier 0. Full-folder static and LLM-stage scan of the release tree: 0 findings, score 0, SAFE, analysis complete, no baseline. Details: `tests/TEST-REPORT.md`.

## Before publishing

From the skill folder:

```
python -B tests/run_tests.py
python scan_skill.py . --out SCAN_OUT_FOLDER
```

The second line is the SkillSpector scan (static stage, then the LLM stage); run it from the SkillSpector checkout or give its full path, and keep the output folder outside the skill. Record the result with your publishing gate.

## Known gaps

Not implemented: histogram, box plot, heatmap, scatter plot, map, sequence diagram, network graph, infographic, PDF, 3MF, chart PNG (there is only a PNG byte encoder, no rasteriser), matplotlib and Pillow paths. Prose diagrams use simple clause rules; restructure prose into `A -> B` lines for reliable results. Rendered examples were checked by the structural validator, not by a human eye.

# Worked examples and composition

All data below is synthetic. Rendered results are in assets/screenshots/.

## A. Prose to flowchart

Input: `user submits form, service validates, on error returns to form, on success writes to db`

Command: `python3 scripts/router.py --intent "flowchart" --text "user submits form, service validates, on error returns to form, on success writes to db" --out out/form_flow.svg`

Result: 3 nodes (User submits form, Service validates as a decision diamond, Writes to db) and 3 edges: error loops back, success continues. The router warns that prose was parsed with simple clause rules. Provenance: no steps invented. Picture: assets/screenshots/example-2-flowchart.svg

## B. CSV to bar chart

Input: `Region,Sales / EMEA,120 / APAC,98 / AMS,145 / LATAM,76`. Result: 4 bars with value labels, y axis from zero. Picture: assets/screenshots/example-1-bar.svg

## C. Architecture lines to diagram

Input (restructured from prose by you first):

```
React SPA -> API gateway
API gateway -> Auth service
API gateway -> Orders service
Orders service -> Postgres : reads and writes
Orders service -> Event queue : publish
group Edge: React SPA, API gateway
group Services: Auth service, Orders service
group Data: Postgres, Event queue
```

Result: left-to-right layered diagram, nodes tinted and dash-styled per group, legend, edge labels. With `--sources` on svg_flow.py, a .dot and a .mmd file are also written for the user's own tools. Picture: assets/screenshots/example-3-architecture.svg

## D. 3D request to STL

Input: `40x20x10 mm bracket with two 4 mm holes, 20 mm apart`. Result: ASCII STL (284 triangles, watertight, volume 7750.28 cubic mm, matching 40 x 20 x 10 minus two 32-sided holes), an OpenSCAD source file, and an isometric preview SVG. Picture: assets/screenshots/example-4-bracket.svg

## Composition with other skills

| Upstream skill (spec no.) | What it hands over | What this skill returns |
|---|---|---|
| triaging-production-incidents (06) | Timeline or metric rows as CSV | Line chart or table of the incident |
| profiling-data-quality (08) | Null-rate and distribution rows | Bar chart of null rates |
| documenting-data-pipelines (09) | Lineage as `A -> B` lines | Flow diagram plus .dot and .mmd source |
| drafting-structured-reports (10) | Report body that needs figures | SVG figures with provenance to embed |
| mapping-compliance-controls (12) | Control coverage matrix | Table image (heatmap shading is not implemented) |
| reconciling-financial-records (20) | Variance rows | Bar chart with negative values |

Caller contract: pass intent, the data or text, an optional type or format, and a relative output path. Receive artifact path, visual type, renderer, provenance and warnings.

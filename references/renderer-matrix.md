# Renderer matrix

Every type is drawn with Tier 0 (you write SVG) or Tier 1 (bundled script). Tier 2 tools are optional and user-run on emitted source.

| Input looks like | Visual type | Tier 0 / Tier 1 | Tier 2 option (user-run) | Default format |
|---|---|---|---|---|
| Table with labels and numbers, "compare" | bar | SVG / svg_chart.py bar | matplotlib | SVG |
| Numbers over time (months, quarters, dates) | line | SVG / svg_chart.py line | matplotlib | SVG |
| Parts of a whole, up to 6 positive slices | pie | SVG / svg_chart.py pie | matplotlib | SVG |
| Rows and columns to show as is | table | SVG / svg_table.py | none | SVG |
| Steps and decisions | flowchart | SVG / svg_flow.py | Mermaid (emitted .mmd) | SVG |
| Components, services, grouped systems | architecture | SVG / svg_flow.py with groups | Graphviz (emitted .dot) | SVG |
| Box or plate with round holes, dimensions in mm | 3d-model | SVG preview / stl_write.py | OpenSCAD (emitted .scad) | STL plus preview SVG |

## Routing rules

1. An explicit type or format from the user wins.
2. Otherwise score keywords in data/patterns.json plus the shape of the data (time-like labels favor line; arrow lines favor flowchart; group lines favor architecture; dimensions plus a 3D word favor 3d-model).
3. Ties between pie and line ask one question: trend over time or share of a total. Other ties use a fixed priority.
4. No score at all: ask what the visual should show.

## Not provided

Histogram, box plot, heatmap, scatter plot, map, sequence diagram, network graph, infographic, PDF, 3MF and chart PNG are not implemented. Tier 0 can draw simple versions by hand, flagged as hand-written. For the rest, say so and suggest a Tier 2 tool the user runs themselves. PNG: scripts/png_write.py only encodes pixel rows you supply.

## Degradation ladder

SVG chart, then table SVG, then Markdown table text. Diagram, then Markdown edge list.

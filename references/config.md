# Configuration

There are no environment variables and no config the skill reads from outside its folder. All limits live in data/patterns.json under "limits". Edit that file to change them.

| Key | Default | Meaning |
|---|---|---|
| max_input_bytes | 10485760 | Larger input is cut at a line boundary, with a warning |
| max_cells | 50000 | Rows beyond this are dropped, with a warning |
| max_retries | 2 | Chart and table render retries (larger canvas) before falling back; diagrams are not retried |
| max_chart_points | 60 | Categories drawn per chart |
| max_chart_series | 6 | Series drawn per chart |
| max_table_rows, max_table_cols | 200, 12 | Table size drawn |
| max_diagram_nodes, max_diagram_edges | 60, 120 | Larger diagrams are refused; split them |
| max_label_chars | 60 | Labels are shortened |
| max_pie_slices | 6 | More slices fall back to bar |
| max_svg_bytes | 4194304 | Output size cap; also the size limit when validating an output file (SVG, PNG and the rest) |
| max_holes, min_wall_mm, max_dim_mm | 20, 1.0, 500 | 3D part limits |
| min_dim_mm | 1.0 | Smallest box length, width or height accepted |
| min_hole_mm | 1.0 | Smallest hole diameter accepted |

Output location: one relative path passed as an argument (for example `--out out/chart.svg`). Allowed suffixes: svg, stl, dot, mmd, scad, png, txt, md.

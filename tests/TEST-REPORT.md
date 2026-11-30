# Test report: visual-output (MIT)

Command: `python -B tests/run_tests.py` (standard library unittest, Windows, Python 3.x).

Result of the final run: 91 tests, 89 passed, 2 skipped, 0 failed.

Skipped: `test_symlink_escape` and `test_output_dir_symlink_escape`. Creating symlinks is not permitted for this Windows account, so the symlink-escape checks did not run here. The path code resolves real paths before confinement; run the suite on a host that allows symlinks to exercise them.

## Coverage

- Frontmatter: exact name, description limits, no angle brackets, MIT, allowed-tools exactly Read Write, owner ACME, compatibility length, body under 500 lines, every referenced file exists, every reference doc is linked from SKILL.md.
- Folder: LICENSE text, line-ending attributes, README images, no hidden or bidi characters, no forbidden strings, no bytecode left, scripts import only from an allowlist at file top level, no dynamic-code calls, only allow-listed attributes of the os module.
- Positive: bar (single, grouped, negative), line, pie, table, flowchart (arrows, unicode arrow, cycle, long edge, prose), architecture with groups, JSON series, STL with 0 to 3 holes (volume equals the analytic value, watertight), preview, router end to end.
- Negative and edge: empty, ragged, non-numeric, deeply nested JSON, cell-cap truncation, pie rejections and fallback to bar, node and edge limits, oversize inline text, non-UTF-8 and BOM, NUL bytes, magic-byte mismatch, spreadsheet and credential-style suffixes, unicode and XML-special labels, ambiguous intent asks one question.
- Injection and guards: instruction-like cell text is drawn as data with a warning and nothing runs; traversal, absolute, drive-letter and UNC paths rejected; bad output suffix rejected; overwrite refused (numbered name used) unless explicitly allowed; size cap on output.
- Validator: script, animation, foreign-object, external href, event handler, DTD, malformed XML, wrong root, blank, missing size, low contrast, count mismatch, overlapping nodes; STL missing facet, inverted normals, NaN, empty, garbage, binary STL; PNG and PDF structure.
- Golden: bar chart SVG and bracket STL are byte-stable (`tests/fixtures/golden`).
- Review fixes: overflow values refused, unexpected errors reported cleanly with exit code 3, sign and exponent refusal for 3D sizes, no orphan files when a sibling output name exists, self-loops drawn and counted, two-way edges on separate paths, no diamonds and legend-sized canvas for architecture diagrams, label fitting, validator never raising, golden fixtures checked independently.
- eval.json: 7 cases executed through the router.

Hostile inputs are built in memory from string fragments. Tests that need files use a throwaway folder under `tests/` that is removed afterwards.

## Static scan

Command: SkillSpector `scan_skill.py` on the full skill folder, static mode, no baseline.
Result: 0 findings, risk 0, SAFE, analysis complete. The LLM stage was not run.

## Not verified

- Rendered SVGs were not viewed in a browser or by a human; they pass the structural validator only. Edge routing through nodes in dense diagrams is not guaranteed.
- No external renderer (Graphviz, Mermaid, OpenSCAD) was run on the emitted source files.

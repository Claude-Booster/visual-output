# Tier 0: rules for writing the SVG yourself

When you write an SVG with the Write tool (no scripts), follow these rules exactly. They match what the bundled scripts emit and what validate_artifact.py checks.

## Required

1. Root element: `<svg xmlns="http://www.w3.org/2000/svg" width="W" height="H" viewBox="0 0 W H" role="img" aria-labelledby="vo-t vo-d">` with finite positive width and height (at most 20000).
2. First children: `<title id="vo-t">` and `<desc id="vo-d">` that describe the content, then a white background `<rect>`.
3. Escape every piece of text that comes from the input: `&` to `&amp;`, less-than to `&lt;`, greater-than to `&gt;`, double quote to `&quot;`. Strip control characters and bidirectional or zero-width characters. Shorten labels to 60 characters with an ellipsis.
4. Draw only what is in the data: one mark per data point, and say how many in the desc text.
5. Charts: axes, tick labels, a title, value labels where they fit, a legend when there is more than one series. Differ series by shape, dash or pattern as well as color.
6. Diagrams: arrowheads via a `<marker>` in `<defs>`; node boxes must not overlap; label every decision branch.
7. Text contrast at least 4.5:1 against its background (see style.md). White text only on the dark palette colors.

## Forbidden

- Script elements, animation or set elements, foreign-object elements.
- Event-handler attributes (names starting with "on").
- Any external link, remote image, remote font, or `url(...)` that is not a local `#id`.
- Embedded data URIs and DTD or entity declarations.
- HTML comments.
- Static only: no motion, no transitions.

## Source files for other renderers

For diagrams and 3D you may also Write a `.dot`, `.mmd` or `.scad` text file for the user to render with their own tools. Quote labels, remove backslashes, and never include shell text. Do not run those tools.

## Before returning

Re-read the file you wrote and run the checklist in SKILL.md. State in the provenance line that the SVG was hand-written (Tier 0) and not machine validated unless the user ran scripts/validate_artifact.py.

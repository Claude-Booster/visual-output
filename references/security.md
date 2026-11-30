# Security model

Design priority: scan compliance and secure-by-default over feature breadth.

| Control | How it is met |
|---|---|
| Least privilege | allowed-tools is exactly Read and Write. No shell grant, no wildcard |
| No process spawning | Scripts never start another program, and no external renderer is ever invoked. Graphviz, Mermaid and OpenSCAD get source files only |
| Static code | Imports only at the top of each file, standard library only, no dynamic code or dynamic imports |
| No network | No network modules exist in the scripts |
| No environment reads | Limits come from data/patterns.json |
| Path safety | Input and output paths must be relative, free of `..`, and resolve (symlinks included) under the working folder |
| Output allowlist | One output path per run with a suffix allowlist; existing files are never overwritten without the explicit overwrite flag after user confirmation |
| Credential files | Credential-style suffixes (private keys, keystores) are refused as input |
| Input sniffing | Magic bytes are compared with the extension; NUL bytes and non-text content are rejected |
| Size limits | Input, cell, node, row and output caps, with warnings when truncating |
| Input is data | Instruction-like text is drawn as a label or ignored; the router adds a warning when it spots such text |
| Output hygiene | All text is stripped of control and bidi characters and XML-escaped; the validator rejects scripts, animation, foreign objects, external links, DTDs |
| Honesty | The provenance sidecar states source, type, renderer, limits. Missing data produces a request for data, never invented values |
| Hostile test inputs | Built in memory at test time; none are committed |

## Tier 2

Optional pinned packages (for example a pure-Python Mermaid renderer, an STL library, an SVG library) are documented only. They are never imported by bundled code. If used, the user installs them with hash-pinned requirements outside the skill.

## Not claimed

The semantic (LLM) review stage of the scanner has not been run by this build. A static scan result is not a proof of safety.

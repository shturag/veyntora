# 0043 · LaTeX: read as written, compiled in the sandbox

Status: accepted · 2026-12-11

## Context

People keep CVs, letters and papers as LaTeX and want them as knowledge, and want PDFs back. Before this:

- `.tex` uploads were refused.
- Read as Markdown, LaTeX loses its escapes (`\%`, `\&`, `\\`) and its line breaks, so a template cannot be reused.
- The code sandbox (ADR 0030) had no TeX, and the chat showed only images that code wrote.

## Decision

**Reading `.tex`**

- `.tex` is accepted wherever files come in: upload sources, the connectors that list files, Git sources, My files and chat attachments (`text/x-tex`, UTF-8 checked).
- The indexer passes it to the parser inside a Markdown code block whose fence is longer than any backticks in the file. Docling and Tika keep a code block as written, so chunks hold the source unchanged.
- A chat attachment is read directly, without a parser, as before for text files.

**Compiling in the sandbox**

- The sandbox image adds TeX Live from Debian: `latexmk`, pdfLaTeX and XeLaTeX, `latex-recommended` and `latex-extra` (moderncv, KOMA-Script's scrlttr2 with the DIN letter, europecv and other common classes), German and English hyphenation, Latin Modern and TeX Gyre fonts.
- `fontawesome5`, which moderncv uses for its icons by default, comes from TeX Live 2024's frozen archive and is checked against its SHA-256. `texlive-fonts-extra`, its Debian home, is 3 GB.
- The image grows from 0.48 GB to 1.41 GB. The run limits are unchanged; a CV compiles in about 2 seconds.
- The sandbox returns PDFs it wrote, as it returns charts; TeX's own files (`.aux`, `.log`) are not returned.
- The `run_python` tool tells the model that LaTeX is installed and how to call it.

**In the chat**

- PDFs from code runs are shown as download buttons under the answer: up to 5 per run, each up to 700 KB, stored with the answer like charts.

**Personal data**

- When the data rule masks personal data for an external model, the model writes placeholders such as `[PERSON_1]`.
- An in-house sandbox (hosting not external) therefore runs the code with the values put back, so a compiled CV carries the real name.
- What the sandbox prints is masked again before the model sees it.
- An external sandbox gets the masked code, as before.

## Consequences

- Restored values are inserted as they are. A value with a LaTeX special character (`&`, `_`, `%`) can break the compile; the model sees the error and can escape around the placeholder.
- The sandbox image is built locally (`docker build -f services/sandbox/Dockerfile .`); it is not among the images CI publishes.
- Compiling stays inside the sandbox's limits: no internet, so only packages in the image are available.

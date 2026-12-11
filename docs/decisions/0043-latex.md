# 0043 · LaTeX: read as written, compiled by an MCP tool

Status: accepted · 2026-12-11

## Context

People keep CVs, letters and papers as LaTeX and want them as knowledge, and want PDFs back. Before this:

- `.tex` uploads were refused.
- Read as Markdown, LaTeX loses its escapes (`\%`, `\&`, `\\`) and its line breaks, so a template cannot be reused.
- Nothing in Veyntora compiled LaTeX, and tool results could not carry files.

## Decision

**Reading `.tex`**

- `.tex` is accepted wherever files come in: upload sources, the connectors that list files, Git sources, My files and chat attachments (`text/x-tex`, UTF-8 checked).
- The indexer passes it to the parser inside a Markdown code block whose fence is longer than any backticks in the file. Docling and Tika keep a code block as written, so chunks hold the source unchanged.
- A chat attachment is read directly, without a parser, as before for text files.

**Compiling: an MCP server, `services/latex`**

- One tool, `compile_latex(source, filename, engine)`, returns the PDF as an embedded file (`application/pdf`) and a one-line summary for the model. On failure it returns the log's errors with their line numbers, so the model can fix the LaTeX and try again.
- An MCP tool, not the code interpreter: any chatbot with tools can use it, admins grant it like other tools, and the sandbox stays small. An earlier version of this decision put TeX into the sandbox; it was moved here.
- **Read-only** (`readOnlyHint`): it changes nothing, so it runs without an approval.
- **TeX Live from Debian:** `latexmk`, pdfLaTeX and XeLaTeX (`auto` picks XeLaTeX when the document loads `fontspec`), `latex-recommended` and `latex-extra` (moderncv, KOMA-Script's scrlttr2 with the DIN letter, europecv and other common classes), German and English hyphenation, Latin Modern and TeX Gyre fonts. Image size 1.2 GB.
- `fontawesome5`, which moderncv uses for its icons by default, comes from TeX Live 2024's frozen archive and is checked against its SHA-256. `texlive-fonts-extra`, its Debian home, is 3 GB.

**Isolation**

- Container: read-only file system, 512 MB `/tmp` in memory, all capabilities dropped, `no-new-privileges`, user `nobody`, 2 CPUs, 2 GB, 128 processes. No published port: only Veyntora's containers reach it.
- Each compile: its own empty folder, deleted afterwards; no shell commands (`shell_escape=f`); TeX reads and writes only there and in its installation (`openin_any=p`, `openout_any=p`); 45 s CPU, 60 s wall time (the process group is killed), 1 GB memory, 50 MB per file; at most 2 at a time.
- Limits on input and output: 200,000 characters of source, 5 MB of PDF.
- Optional key: with `VEY_LATEX_MCP_KEY` set, the server needs it as a bearer token, entered under Tools (MCP).
- The source is not logged.

**Files in tool results** (any MCP tool)

- The MCP client keeps PDFs and pictures that a tool returns (embedded blobs, image blocks): up to 5 per call, each up to 3 MB. The model sees only their names, or the tool's own text.
- Agent mode collects them, up to 10 per answer, and an answered message carries them. The chat shows PDFs as download buttons under the answer.
- Personal data: agent mode already unmasks tool arguments before a tool runs (ADR 0019), so a compiled CV carries the real name while the model sees placeholders.

**Code interpreter**

- PDFs that Python code writes (for example with matplotlib) are returned and offered as downloads, like charts.
- When personal data is masked for an external model, an in-house sandbox runs the code with the values put back, and what it prints is masked again before the model sees it. An external sandbox gets the masked code.

## Consequences

- Admins start the server with `docker compose --profile latex up -d` and add it under **Tools (MCP)** as `http://latex:8000/mcp`. A chatbot then offers it in Agent mode.
- Restored personal data is inserted as it is: a value with a LaTeX special character (`&`, `_`, `%`) can break the compile. The model sees the error and can escape around the placeholder.
- No internet while compiling: only packages in the image are available. Documents needing other packages fail with "File … not found" in the log.
- Answers carry the files in their stored message (base64), so a conversation with several PDFs is larger.

# Changelog

Notable changes, newest first. Versions follow [Semantic Versioning](https://semver.org).

## Unreleased

### Added

- **LaTeX** (ADR 0043): `.tex` files are accepted by uploads, connectors, Git sources, My files and chat attachments, and kept exactly as written. A new optional MCP server, `services/latex` (`docker compose --profile latex up -d`), compiles LaTeX to PDF (pdfLaTeX, XeLaTeX, moderncv, KOMA-Script letters, German); in Agent mode the PDFs appear as download buttons under the answer.
- **Files from tools:** MCP tools can return PDFs and pictures for the person; the code interpreter offers PDFs it writes as downloads too.

### Fixed

- Security updates: dnspython 2.9.2; the web image installs Alpine's fixes (busybox, OpenSSL).
- `make` set a broken `PYTHONPATH` (a file name glued to the channels path).
- Agents on Claude (Anthropic API) failed with "Something went wrong" as soon as they had tools: tool schemas went out in strict mode, which the API refuses unless every object sets `additionalProperties: false` (MCP tools and the built-in search do not). Strict is now used only for such closed schemas.
- With "Parent chunk: Section", a passage longer than its section's 6,000-character cap (a whole CV in one large chunk) reached the model cut to the cap. The longer of the two is used now.
- The LaTeX server lacked `lmodern.sty` (Latin Modern for pdfLaTeX), which many CV templates load.
- Answers with code were withheld as "cited sources that were not provided": `[6]` in `\newcommand{\cventry}[6]` counted as a citation. Code blocks and inline code no longer count for citations or groundedness.

Planned: voice (speech-to-text and text-to-speech providers; ask by voice, hear answers). See the README's Roadmap.

## 1.0.0 · 2026-11-10

The first release: a self-hosted knowledge platform with answers from documents people may read, agents that ask before they act, and a web console for every setting. What changed most in the weeks before it:

### Added

- **Reading per data source** (ADR 0040): Auto, fast text (pypdf), layout (Docling) or a vision model per page; file types, size and include/exclude patterns; re-read everything.
- **Apache Tika** as a second document parser.
- **pgvector** as a second vector store (ADR 0042): chunks in PostgreSQL, hybrid search with full-text search, permissions in every query.
- **Websites** (ADR 0041): sign-in (token, basic, cookie, header), JavaScript rendering through an optional browser service, sitemaps (also compressed), ignore `?query`, subdomains, a delay between requests.
- **Small talk** (ADR 0039): a labelled reply to greetings and "what can you do?", in Fast and Agent mode.
- **Chatbot details** editable after creating: name, short name, description, welcome message; copy settings or sources from another chatbot.
- **Knowledge health**: each finding lists its documents with Re-read, Exclude and Use again.
- **Notifications**: tabs, day groups, an icon per kind.
- **Data subject requests** can be rejected with a reason.
- **`make e2e-stack`**: every end-to-end test on its own throwaway stack.
- **Walkthroughs**: 20 recordings and a five-minute tour.

### Changed

- Pipeline settings grouped under sub-headings; the wizard opens on step 1 (Ingestion).
- Admin console sidebar grouped as Build, Knowledge, Connections, Operate, Govern.
- German texts address people as "Sie".

### Fixed

- Environment mode: migrate and the services agree on the version, so a stack set up from the environment no longer waits on the Setup page.
- Two uploads at once no longer fail when creating "My files".
- A step just added to an automation stays open in its editor.
- Dates read the same in the server's and the browser's engine (no React error in Safari).
- Images take Debian security updates at build time.
- Titles that are author lines or headings are replaced by one from the file name.

"""The LaTeX MCP server (ADR 0043). Compiling needs TeX Live (the image has it)."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from veyntora_providers import mcp_client

_spec = importlib.util.spec_from_file_location(
    "latex_server", Path(__file__).parents[1] / "server.py"
)
assert _spec and _spec.loader
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)

CV = r"""\documentclass[11pt,a4paper,sans]{moderncv}
\moderncvstyle{classic}
\usepackage[ngerman]{babel}
\name{Max}{Müller}
\email{max@example.org}
\begin{document}
\makecvtitle
\section{Erfahrung}
\cventry{2024}{Data Engineer}{ACME \& Co.}{Berlin}{}{30\,\% schneller}
\end{document}
"""


def test_the_engine_follows_the_document() -> None:
    assert server._engine(CV, "auto") == "pdflatex"
    assert server._engine("\\usepackage[no-math]{fontspec}", "auto") == "xelatex"
    assert server._engine(CV, "xelatex") == "xelatex"


def test_the_log_gives_the_error_with_its_line() -> None:
    log = "(./cv.tex\n! Undefined control sequence.\nl.9 \\cvenrty\n{2024}\nmore\n"
    assert server._errors(log).startswith("! Undefined control sequence.\nl.9 \\cvenrty")


async def test_a_pdf_comes_back_as_a_file_for_the_person(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str, str]] = []

    def fake(source: str, name: str, engine: str) -> tuple[bytes, int]:
        seen.append((name, engine))
        return b"%PDF-1.5 cv", 2

    monkeypatch.setattr(server, "compile_pdf", fake)
    async with Client(server.mcp) as client:
        outcome = await mcp_client.call_tool(
            client, "compile_latex", {"source": CV, "filename": "cv-en.tex"}
        )
    assert seen == [("cv-en", "pdflatex")] and not outcome.is_error
    assert [(f.name, f.mime, f.content) for f in outcome.files] == [
        ("cv-en.pdf", "application/pdf", b"%PDF-1.5 cv")
    ]
    # The model sees the summary, not the PDF.
    assert outcome.text.startswith("Compiled cv-en.pdf with pdflatex: 2 pages")
    assert "%PDF" not in outcome.text


@pytest.mark.parametrize("filename", ["../etc/passwd", "a b", ""])
async def test_odd_filenames_are_refused(filename: str) -> None:
    with pytest.raises(ToolError, match="filename"):
        await server.compile_latex(CV, filename)


@pytest.mark.skipif(shutil.which("latexmk") is None, reason="needs TeX Live")
def test_compiles_a_cv_and_reports_errors() -> None:
    pdf, pages = server.compile_pdf(CV, "cv", "pdflatex")
    assert pdf.startswith(b"%PDF") and pages == 1
    with pytest.raises(ToolError, match="Undefined control sequence"):
        server.compile_pdf(CV.replace("\\makecvtitle", "\\makecvtitel"), "cv", "pdflatex")
    # TeX may not read files outside its folder.
    with pytest.raises(ToolError):
        server.compile_pdf(CV.replace("\\makecvtitle", "\\input{/etc/hostname}"), "cv", "pdflatex")

"""LaTeX compiler as an MCP server (ADR 0043): one tool, compile_latex, returns the PDF.

Admins add it under Tools (MCP) with the address http://latex:8000/mcp; chatbots with
tools (Agent mode) can then turn LaTeX into a PDF that people download from the answer.

Each compile runs latexmk in its own empty folder, which is deleted afterwards, with
limits on CPU time, memory, file size and wall time. TeX may not run shell commands and
may read and write only inside that folder and its own installation. Nothing is kept
between compiles and nothing is logged of the source.

Transport: streamable HTTP at /mcp. When MCP_API_KEYS is set, every request except
/health needs `Authorization: Bearer <key>`.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import os
import re
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Literal

import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import BlobResourceContents, EmbeddedResource, TextContent, ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse

API_KEYS = [k.strip() for k in os.environ.get("MCP_API_KEYS", "").split(",") if k.strip()]
MAX_SOURCE_CHARS = 200_000
MAX_PDF_BYTES = 5 * 1024 * 1024
WALL_SECONDS = 60
CPU_SECONDS = 45
MEMORY_BYTES = 1024 * 1024 * 1024
FILE_BYTES = 50 * 1024 * 1024
LOG_CHARS = 3000
# Compiles at the same time; more wait their turn.
SLOTS = asyncio.Semaphore(int(os.environ.get("LATEX_PARALLEL", "2")))

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
_FONTSPEC = re.compile(r"\\usepackage\s*(\[[^\]]*\])?\s*\{[^}]*\b(fontspec|unicode-math)\b")
_PAGES = re.compile(r"Output written on .*?\((\d+) pages?")

mcp = MCPServer(
    name="latex",
    instructions=(
        "Use compile_latex to turn a complete LaTeX document into a PDF. The person gets "
        "the PDF as a download. If it fails, fix the LaTeX from the log and compile again."
    ),
)


def _limits() -> None:  # pragma: no cover - runs in the child process
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))


def _engine(source: str, engine: str) -> str:
    if engine != "auto":
        return engine
    return "xelatex" if _FONTSPEC.search(source) else "pdflatex"


def _errors(log: str) -> str:
    """The log's error messages with the lines that locate them, else its end."""
    lines = log.splitlines()
    picked: list[str] = []
    for i, line in enumerate(lines):
        if line.startswith("!"):
            picked.extend(lines[i : i + 4])
    text = "\n".join(picked) if picked else "\n".join(lines[-30:])
    return text[-LOG_CHARS:]


def compile_pdf(source: str, name: str, engine: str) -> tuple[bytes, int]:
    """Compiles `source`; returns the PDF and its page count, or raises ToolError."""
    folder = Path(tempfile.mkdtemp(prefix="tex-"))
    try:
        (folder / f"{name}.tex").write_text(source, encoding="utf-8")
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(folder),
            "TEXMFVAR": str(folder / ".texmf-var"),
            # No shell commands; reading and writing only here and in the installation.
            "shell_escape": "f",
            "openin_any": "p",
            "openout_any": "p",
        }
        flag = "-xelatex" if engine == "xelatex" else "-pdf"
        cmd = ["latexmk", flag, "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"]
        proc = subprocess.Popen(  # noqa: S603 - a fixed command; the source is a file
            cmd,
            cwd=folder,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=_limits,  # noqa: PLW1509 - limits must be set in the child
        )
        try:
            proc.communicate(timeout=WALL_SECONDS)
        except subprocess.TimeoutExpired:
            raise ToolError(
                f"Stopped: compiling took longer than {WALL_SECONDS} seconds."
            ) from None
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
        log_file = folder / f"{name}.log"
        log = log_file.read_text(encoding="utf-8", errors="replace") if log_file.exists() else ""
        pdf = folder / f"{name}.pdf"
        if proc.returncode != 0 or not pdf.exists():
            raise ToolError(f"LaTeX failed ({engine}). From the log:\n{_errors(log)}")
        data = pdf.read_bytes()
        if len(data) > MAX_PDF_BYTES:
            raise ToolError(f"The PDF is larger than {MAX_PDF_BYTES // 1024 // 1024} MB.")
        pages = _PAGES.search(log)
        return data, int(pages.group(1)) if pages else 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@mcp.tool(
    name="compile_latex",
    description=(
        "Compile a complete LaTeX document (from \\documentclass to \\end{document}) into a "
        "PDF, which the person can download. TeX Live with pdfLaTeX and XeLaTeX: moderncv, "
        "KOMA-Script (scrlttr2 with the DIN letter), europecv, fontawesome5, TeX Gyre and "
        "Latin Modern fonts, German and English. No internet and no other files: put "
        "everything in the one document. On failure the result is the log's errors."
    ),
    # Read-only: it changes nothing, so clients such as Veyntora need no approval.
    annotations=ToolAnnotations(
        read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
    structured_output=False,
)
async def compile_latex(
    source: str,
    filename: str = "document",
    engine: Literal["auto", "pdflatex", "xelatex"] = "auto",
) -> list[Any]:
    """Compile LaTeX to PDF.

    Args:
        source: The complete LaTeX document.
        filename: The PDF's name without extension, e.g. "cv-en" (letters, digits, - _ .).
        engine: "auto" uses XeLaTeX when the document loads fontspec, else pdfLaTeX.
    """
    if not source.strip():
        raise ToolError("The LaTeX source is empty.")
    if len(source) > MAX_SOURCE_CHARS:
        raise ToolError(f"The LaTeX source is longer than {MAX_SOURCE_CHARS} characters.")
    name = re.sub(r"\.(tex|pdf)$", "", filename.strip(), flags=re.IGNORECASE)
    if not _NAME.fullmatch(name):
        raise ToolError("Use a filename of letters, digits, '-', '_' or '.', e.g. cv-en.")
    chosen = _engine(source, engine)
    async with SLOTS:
        data, pages = await asyncio.to_thread(compile_pdf, source, name, chosen)
    size = f"{max(1, round(len(data) / 1024))} KB"
    return [
        TextContent(
            type="text",
            text=f"Compiled {name}.pdf with {chosen}: {pages} page{'' if pages == 1 else 's'}, "
            f"{size}. "
            "It is offered to the person to download.",
        ),
        EmbeddedResource(
            type="resource",
            resource=BlobResourceContents(
                uri=f"file:///{name}.pdf",
                mime_type="application/pdf",
                blob=base64.b64encode(data).decode(),
                _meta={"title": f"{name}.pdf"},
            ),
        ),
    ]


@mcp.custom_route("/health", methods=["GET"])  # type: ignore[untyped-decorator]
async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


class RequireBearer:
    """With MCP_API_KEYS set, rejects requests without one of them; /health stays open."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if API_KEYS and scope["type"] == "http" and scope["path"] != "/health":
            header = dict(scope["headers"]).get(b"authorization", b"")
            token = header[7:].strip() if header.startswith(b"Bearer ") else b""
            if not any(secrets.compare_digest(token, k.encode()) for k in API_KEYS):
                res = JSONResponse({"detail": "Invalid or missing API key"}, status_code=401)
                await res(scope, receive, send)
                return
        await self.app(scope, receive, send)


def app() -> Any:
    return RequireBearer(
        mcp.streamable_http_app(
            host="0.0.0.0",  # noqa: S104 - reached by Veyntora's containers only
            # Veyntora's containers call it as latex or host.docker.internal.
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=[
                    h.strip()
                    for h in os.environ.get(
                        "ALLOWED_HOSTS", "localhost:*,127.0.0.1:*,latex:*,host.docker.internal:*"
                    ).split(",")
                ],
                allowed_origins=[],
            ),
        )
    )


if __name__ == "__main__":
    uvicorn.run(app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))  # noqa: S104

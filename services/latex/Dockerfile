# LaTeX compiler as an MCP server (ADR 0043).
# Build from the repository root: docker build -f services/latex/Dockerfile .
FROM python:3.12.16-slim-trixie

# TeX Live from Debian: pdfLaTeX, XeLaTeX, latexmk, KOMA-Script letters (scrlttr2),
# moderncv and the other common classes, German hyphenation, Latin Modern and TeX Gyre
# (OpenType for XeLaTeX too). Not texlive-fonts-extra (3 GB): of it only fontawesome5 is
# added below, the icons moderncv uses by default.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        fonts-lmodern \
        fonts-texgyre \
        latexmk \
        lmodern \
        tex-gyre \
        texlive-fonts-recommended \
        texlive-lang-english \
        texlive-lang-german \
        texlive-latex-base \
        texlive-latex-extra \
        texlive-latex-recommended \
        texlive-xetex \
    && rm -rf /var/lib/apt/lists/*

# fontawesome5 from TeX Live 2024's frozen archive, checked against its hash.
ARG FONTAWESOME5_URL=https://ftp.math.utah.edu/pub/tex/historic/systems/texlive/2024/tlnet-final/archive/fontawesome5.tar.xz
ARG FONTAWESOME5_SHA256=4d85aab86f679d360e7c7c812a055d9c03dd658e31bccfca4a97604497b0cc1c
RUN python - <<EOF
import hashlib, io, tarfile, urllib.request
data = urllib.request.urlopen("${FONTAWESOME5_URL}", timeout=60).read()
assert hashlib.sha256(data).hexdigest() == "${FONTAWESOME5_SHA256}", "fontawesome5: wrong hash"
with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as tar:
    tar.extractall("/usr/local/share/texmf", filter="data")
EOF
RUN mktexlsr /usr/local/share/texmf \
    && updmap-sys --nohash --enable Map=fontawesome5.map >/dev/null

COPY services/latex/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --no-compile -r /tmp/requirements.txt && rm /tmp/requirements.txt
COPY services/latex/server.py /app/server.py

# Runs as nobody on a read-only file system; each compile writes only to its folder in /tmp.
USER 65534:65534
WORKDIR /tmp
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"]
CMD ["python", "-I", "/app/server.py"]

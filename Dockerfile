FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir . \
    && /opt/venv/bin/python -c "from pathlib import Path; import traffictwin; Path('/opt/venv/ui').symlink_to(Path(traffictwin.__file__).parent / 'ui')"

FROM python:3.12-slim
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp/traffictwin \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none \
    TRAFFICTWIN_WORKSPACE_PATH=/tmp/traffictwin/demo \
    TRAFFICTWIN_REGISTRY_PATH=/tmp/traffictwin/demo/registry.sqlite \
    TRAFFICTWIN_FIXTURE_PATH=/tmp/traffictwin/demo/bundles

RUN useradd --no-create-home --home-dir "$HOME" --no-log-init --uid 10001 traffictwin
USER traffictwin
WORKDIR /tmp
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"

# Create writable data at runtime under the application's own user.
CMD ["sh", "-c", "umask 077 && traffictwin start \"$TRAFFICTWIN_WORKSPACE_PATH\" --prepare-only && exec streamlit run /opt/venv/ui/workbench/app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true"]

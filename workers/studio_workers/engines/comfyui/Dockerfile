# workers/studio_workers/engines/comfyui/Dockerfile
# ComfyUI worker: lightweight proxy to operator-managed ComfyUI server
# No GPU, no CUDA, no bundled ComfyUI - just HTTP client + workflow templates
#
# Deployment modes (via WORKER_TYPE env var):
#   WORKER_TYPE=comfyui-image  - image generation queue (standard GPU)
#   WORKER_TYPE=comfyui-video  - video generation queue (high-memory GPU)
#
# Requires:
#   COMFYUI_URL - URL of the operator's ComfyUI server
#
# Build context should be workers/ directory:
#   docker build -f studio_workers/engines/comfyui/Dockerfile .

FROM python:3.12-slim
RUN pip install --no-cache-dir --upgrade pip==26.2.2

WORKDIR /app/worker

# Install minimal system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && apt-get install -y --only-upgrade libexpat1 \
    bsdutils libblkid1 liblastlog2-2 libmount1 libsmartcols1 libuuid1 login login.defs passwd mount util-linux \
    libssl3t64 openssl openssl-provider-legacy libzstd1 libc6 libc-bin \
    perl-base gzip libpcre2-8-0 libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /usr/local/bin/uv

# Copy and install base requirements
# Pin every dependency to the versions in workers/uv.lock
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --all-extras --no-emit-project --no-hashes -q -o constraints.txt

COPY studio_workers/requirements.txt .
RUN uv pip install --system --no-cache -r requirements.txt -c constraints.txt

# Copy and install ComfyUI worker requirements
COPY studio_workers/engines/comfyui/requirements.txt requirements.comfyui.txt
RUN uv pip install --system --no-cache -r requirements.comfyui.txt -c constraints.txt

# Copy shared contracts package
COPY studio_workers/contracts/ studio_workers/contracts/

# Copy worker runtime (engine dirs copied selectively below)
COPY studio_workers/*.py studio_workers/
COPY studio_workers/adapters/ studio_workers/adapters/
COPY studio_workers/utils/ studio_workers/utils/

# Copy engine code
COPY studio_workers/engines/__init__.py studio_workers/engines/__init__.py
COPY studio_workers/engines/comfyui/ studio_workers/engines/comfyui/

# Image carries Studio worker source, so the license notice ships with it.
LABEL org.opencontainers.image.title="Self-Host Studio worker (comfyui)" \
      org.opencontainers.image.vendor="Self-Host Hub" \
      org.opencontainers.image.source="https://github.com/selfhosthub/studio" \
      org.opencontainers.image.licenses="LicenseRef-Studio-Use-License"
COPY LICENSE LEGAL.md /app/

# Create non-root user
RUN groupadd -g 1000 worker && useradd -u 1000 -g worker -d /app/worker -s /sbin/nologin worker && chown -R worker:worker /app/worker && mkdir -p /workspace && chown -R worker:worker /workspace

# Default to image generation mode (override with WORKER_TYPE=comfyui-video)
ENV WORKER_TYPE=comfyui-image
# HOME on a 1777 path so caches (~/.cache, whisper) work at any runtime uid,
# including compose user: overrides that have no passwd entry
ENV HOME=/var/tmp/studio-workers/home
ENV WORKSPACE_ROOT=/workspace
# Scratch stays off the /workspace bind mount so writes never depend on host dir ownership
ENV SHS_COMFYUI_OUTPUT_DIR=/var/tmp/studio-workers/comfyui_output

# COMFYUI_URL is REQUIRED - worker will fail to start without it
# Example: COMFYUI_URL=http://your-comfyui-host:8188

# Remove pip from the runtime image
RUN /usr/local/bin/python -m pip uninstall -y pip

USER worker
CMD ["python", "-m", "studio_workers.worker"]

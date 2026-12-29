FROM node:22-bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates chromium ffmpeg fonts-font-awesome fonts-inter python3-venv \
 && rm -rf /var/lib/apt/lists/*

ENV HF_HOME=/models HYPERFRAMES_NO_TELEMETRY=1 PYTHONUNBUFFERED=1
RUN mkdir -p /app/jobs /app/voices /models && chown -R node:node /app /models

# Mesma versão de HYPERFRAMES_PACKAGE em app/agent/tools/hyperframes.py.
USER node
RUN npx --yes hyperframes@0.10.80 browser ensure

# O índice extra traz o PyTorch só para CPU, bem menor que o padrão.
USER root
COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --extra-index-url https://download.pytorch.org/whl/cpu -r /tmp/requirements.txt

# Sem root: o navegador executa HTML e JS gerados pelo LLM.
USER node
WORKDIR /app
COPY --chown=node:node . .
# O volume de cenas herda daqui o dono.
RUN mkdir -p scenes
ENTRYPOINT ["/opt/venv/bin/python", "-m", "app.cli"]

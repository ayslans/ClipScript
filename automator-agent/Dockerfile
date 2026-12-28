FROM node:22-bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates chromium ffmpeg fonts-font-awesome fonts-inter python3-venv \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

ENV HF_HOME=/models HYPERFRAMES_NO_TELEMETRY=1 PYTHONUNBUFFERED=1
RUN mkdir -p /app/jobs /models && chown -R node:node /app /models

# Sem root: o navegador executa HTML e JS gerados pelo LLM.
USER node
# Mesma versão de HYPERFRAMES_PACKAGE em scripts/hyperframes_tools.py.
RUN npx --yes hyperframes@0.10.80 browser ensure

WORKDIR /app
COPY --chown=node:node . .
ENTRYPOINT ["/opt/venv/bin/python", "agent_graph.py"]

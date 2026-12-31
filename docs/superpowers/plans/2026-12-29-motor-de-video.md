# Cenas em vídeo real com o MoneyPrinterTurbo: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o fundo animado dos vídeos narrados por cenas reais montadas pelo MoneyPrinterTurbo (o "motor"), com a voz do usuário sem reverb e em -16 LUFS.

**Architecture:** O motor roda em um contêiner sem porta publicada, com a imagem oficial sem alterações. Depois de `narrate`, o grafo escolhe os termos de busca com a OpenAI e chama a API do motor; o motor busca a narração já pronta em uma rota interna do ClipScript, que imita um servidor de voz compatível com a OpenAI. O ClipScript acompanha a tarefa, baixa o MP4, valida-o e segue com a música e a cópia na pasta, que não mudam.

**Tech Stack:** Docker Compose, MoneyPrinterTurbo 1.3.14, Pexels API, FastAPI, httpx, LangGraph, FFmpeg, pytest, Next.js 16.

**Spec:** `docs/superpowers/specs/2026-12-29-motor-de-video-design.md`

## Global Constraints

- Imagem `ghcr.io/harry0703/moneyprinterturbo:1.3.14`, com a versão fixa. O código do motor não entra no repositório nem é alterado.
- O motor não publica porta. Toda chamada, nos dois sentidos, leva `MOTOR_KEY`, com 32 caracteres ou mais.
- `PEXELS_API_KEY` e `MOTOR_KEY` ficam em `backend/.env.motor`, já coberto por `.env.*` no `.gitignore`. O motor não recebe `OPENAI_API_KEY`. Nenhuma chave em log, código, imagem ou mensagem de erro.
- O Pexels recebe só os termos de busca. O roteiro e a voz não saem da máquina por causa do motor.
- Voz: `highpass=80 Hz`, `-2 dB em 300 Hz`, `+2 dB em 4 kHz`, compressão 2,5:1, `-16 LUFS`, sem reverb.
- Vídeo 1080x1920, cenas de até 5 s na ordem da fala, legenda com o texto do roteiro, sem as músicas do motor.
- Falha do motor vira `UserError`, com o motivo em português. Não há volta silenciosa ao visual antigo.
- Um vídeo por vez. Memória total da WSL: 5 GB.
- Dependência nova declarada: `httpx`, já instalada pela `langchain-openai`.
- Textos e comentários em português, sem travessão. Testes sem internet e sem créditos. Geração real só com autorização do usuário.
- Comandos, a partir da raiz do repositório na WSL:
  - `PYTEST`: `docker run --rm -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD/backend:/app:ro" clipscript-test -q`
  - `RUFF`: `pipx run ruff==0.17.8 check .`
  - `WEB`, em `frontend/` com Node.js 24: `npm run lint && npm test && npm run build`

## Review Focus

1. O motor termina "com sucesso", mas sem legenda: ele só registra um aviso e devolve `subtitle_path` vazio. O vídeo não pode ser dado como pronto (Tarefa 4).
2. Uma consulta de andamento falha no meio de uma montagem de vários minutos: o vídeo não pode ser perdido por uma oscilação (Tarefa 4).
3. O modelo devolve termos a menos, repetidos ou vazios: as cenas seguintes não podem se adiantar em relação à fala (Tarefa 5).
4. O motor devolve um MP4 cortado ou mais curto que a narração: ele não pode substituir o vídeo da semana na pasta (Tarefa 5).
5. O limite de buscas do Pexels acaba no meio da semana, ou a chave está errada: a página precisa dizer o que conferir, sem mostrar a chave (Tarefa 4).

## Estrutura de arquivos

| Arquivo | Papel |
|---|---|
| `infra/motor/iniciar.py` (novo) | Escreve o `config.toml` do motor a partir do ambiente e o inicia |
| `docker-compose.yml` | Serviço `motor` e `backend/.env.motor` na `api` |
| `backend/app/agent/tools/ffmpeg.py` | `VOICE_FILTER` no lugar do reverb; `treat_voice_impl` |
| `backend/app/api/motor_voice.py` (novo) | Rota interna que entrega a narração ao motor |
| `backend/app/agent/tools/motor.py` (novo) | Cliente HTTP do motor: cria, acompanha, baixa e apaga a tarefa |
| `backend/app/agent/nodes/footage.py` (novo) | Nós `choose_terms` e `footage` |
| `backend/app/agent/{graph,schemas,state}.py` | Novo caminho depois de `narrate` |
| `backend/app/services/job_queue.py` | `missing_setup` confere as chaves do motor |
| `frontend/src/components/job-detail.tsx` | Nomes das etapas |
| `README.md`, `CLAUDE.md`, `docs/ux/*` | Instalação, uso e requisitos |

Continuam como estão: `scene_renderer.py`, `plan_scenes` e `render`, usados pela linha de comando sem voz clonada.

---

## Resultado do portão da Tarefa 1 (2026-12-29)

A legenda do motor trocou "dois mil e vinte e sete" por "2027" e "sessenta por cento" por "60%". Pela tabela do passo 7, **a legenda passa ao ClipScript**, que já tem o texto do roteiro com o tempo de cada palavra. O restante passou: isolamento, 1080x1920, duração e tela cheia.

Memória com o Whisper do motor: 2063 MiB no motor e 1792 MiB na `api`, só os processos; 2355 e 2713 MiB com cache de disco. A folga é pequena, então o passo 6 da Tarefa 5 entra no plano.

Estas mudanças prevalecem sobre o texto das tarefas:

- **Tarefa 1:** o motor não usa Whisper. Saem `subtitle_provider`, a seção `whisper` e o volume `clipscript-motor`, se nada mais o usar. Memória e tempo são medidos de novo, também com uma narração de cerca de 60 s.
- **Tarefa 4:** o corpo leva `subtitle_enabled: False`, sem os demais campos de legenda. Saem a conferência de `subtitle_path` e a mensagem "saiu sem legenda".
- **Tarefa 5:** nova função `burn_captions_impl(video_mp4: str, transcript_json: str, output_mp4: str, duration: float, allowed_root: str = ".", log_path: str | None = None) -> str` em `scene_renderer.py`. Ela desenha a legenda atual, com a palavra falada em destaque e contorno escuro, em quadros transparentes sobrepostos ao vídeo do motor, e copia o áudio. O motor grava em `output/render_raw.mp4`; a legenda, em `output/render_voiced.mp4`. Narração sem palavras é erro antes de chamar o motor.
- **Medição final, sem Whisper:** 58,5 s de vídeo em 830 s, com seis threads; pico de 1958 MiB com cache. `mem_limit` de 2450m e `MOTOR_TIMEOUT` de 3600 s.
- **Revisão independente:** o termo sem cena refaz a montagem uma vez, e `wait_until_idle` espera o motor livre antes de narrar.
- **Review Focus 1** passa a ser: o vídeo não pode ficar pronto sem legenda ou com legenda diferente do roteiro.

---

### Task 1: Motor em contêiner, com memória e legenda medidas

Portão do plano: as Tarefas 2 a 6 só começam com o resultado do passo 7 registrado.

**Files:**
- Create: `infra/motor/iniciar.py`
- Modify: `docker-compose.yml`

**Interfaces:**
- Consumes: `backend/.env.motor`, criado pelo usuário.
- Produces: serviço `motor` em `http://motor:8080`, com `GET /ping` sem chave e `/api/v1/*` exigindo o cabeçalho `x-api-key`. Voz pedida em `POST http://api:8000/motor/v1/audio/speech`.

- [ ] **Step 1: Pedir ao usuário o arquivo de chaves**

O usuário cria a chave em https://www.pexels.com/api/ e roda, sem mostrar a chave no chat:

```sh
read -rsp "Chave do Pexels: " P; printf "PEXELS_API_KEY=%s\nMOTOR_KEY=%s\n" "$P" "$(openssl rand -hex 32)" > backend/.env.motor; unset P
```

Conferir só os nomes: `cut -d= -f1 backend/.env.motor`. Expected: `PEXELS_API_KEY` e `MOTOR_KEY`.

- [ ] **Step 2: Criar `infra/motor/iniciar.py`**

O motor só lê chaves do `config.toml`; o script o monta a cada início e apaga as sobras, pois as tarefas dele vivem na memória e se perdem ao reiniciar.

```python
"""Configura o MoneyPrinterTurbo pelo ambiente e o inicia. Roda dentro do contêiner dele."""

import os
import shutil

import toml

config = toml.load("config.example.toml")
config["listen_host"] = "0.0.0.0"
config["app"].update(
    api_key=os.environ["MOTOR_KEY"],
    pexels_api_keys=[os.environ["PEXELS_API_KEY"]],
    video_source="pexels",
    subtitle_provider="whisper",
    max_concurrent_tasks=1,
)
config["whisper"].update(model_size="small", device="cpu", compute_type="int8", language="pt")
config["chatterbox"].update(base_url="http://api:8000/motor/v1", api_key=os.environ["MOTOR_KEY"])
with open("config.toml", "w", encoding="utf-8") as file:
    toml.dump(config, file)

shutil.rmtree("storage", ignore_errors=True)
os.execvp("python3", ["python3", "main.py"])
```

- [ ] **Step 3: Acrescentar o serviço ao `docker-compose.yml`**

```yaml
  # Monta as cenas. Sem porta publicada: só a API fala com ele.
  motor:
    image: ghcr.io/harry0703/moneyprinterturbo:1.3.14
    command: ["python3", "/infra/iniciar.py"]
    env_file: backend/.env.motor
    restart: unless-stopped
    mem_limit: 2500m
    volumes:
      - ./infra/motor:/infra:ro
      - clipscript-motor:/root/.cache
    healthcheck:
      test: ["CMD", "python3", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/ping', timeout=3)"]
      interval: 30s
      timeout: 5s
      start_period: 60s
```

Volume `clipscript-motor` com `name: clipscript-motor`. Na `api`, `env_file` passa a `[backend/.env, backend/.env.jwt, backend/.env.motor]`. Sem `depends_on`: a página abre mesmo com o motor parado.

- [ ] **Step 4: Subir só o motor e conferir o isolamento**

Avisar o usuário antes: a imagem será baixada do GitHub Container Registry. Run: `docker compose up -d motor && docker compose ps motor`

Expected: `healthy`, coluna de portas sem `0.0.0.0` nem `127.0.0.1`. Conferir de um contêiner da mesma rede: `GET /ping` responde 200; `GET /api/v1/tasks` sem chave é recusado e com `x-api-key` responde 200. `docker compose exec motor env | cut -d= -f1` não lista `OPENAI_API_KEY`.

- [ ] **Step 5: Gerar um vídeo de medição, sem OpenAI**

No scratchpad, um servidor HTTP mínimo, ligado à rede do Compose com o apelido `api` (com a `api` real parada), responde a `POST /motor/v1/audio/speech` com o MP3 de `backend/jobs/b00e0951/intermediate/narracao.wav`. Enviar `POST /api/v1/videos` com o corpo da Tarefa 4, o texto de `roteiro.txt` e três termos escritos à mão, por exemplo `["student studying desk", "taking notes", "exam classroom"]`.

Expected: `state` chega a `1`, `videos` tem um item, `subtitle_path` não é vazio.

- [ ] **Step 6: Conferir o resultado**

`ffprobe`: 1080x1920, com áudio, duração a até 1 s da narração. Extrair um quadro por cena e olhar: vídeo em tela cheia, legenda embaixo, acentos corretos. Comparar o texto de `subtitle.srt` com `roteiro.txt`, palavra por palavra.

- [ ] **Step 7: Medir a memória e decidir**

Registrar o pico do motor durante a montagem (`docker stats`, uma leitura por segundo) e o da `api` durante uma narração sem créditos, com `narrate_impl` seguido de `transcribe_audio` no mesmo processo.

| Medida | Decisão |
|---|---|
| Soma dos picos até 4,2 GB | Seguir; `mem_limit` do motor = pico + 25% |
| Soma acima de 4,2 GB, com cada pico abaixo disso | A Tarefa 5 inclui o passo 6, que libera os modelos |
| Pico do motor sozinho acima de 3 GB, ou queda por memória | Parar e apresentar as opções ao usuário |
| Legenda diferente do roteiro | Parar: a legenda passa ao ClipScript, o que muda as Tarefas 4 e 5 |

- [ ] **Step 8: Religar a `api`, apagar a tarefa de medição e fazer o commit**

```bash
git add infra/motor/iniciar.py docker-compose.yml
git commit -m "feat(infra): sobe o MoneyPrinterTurbo como motor de vídeo"
```

---

### Task 2: Voz limpa no lugar do reverb

**Files:**
- Modify: `backend/app/agent/tools/ffmpeg.py`
- Test: `backend/tests/test_pipeline.py` (`test_voice_has_reverb_tail` é substituído)

**Interfaces:**
- Produces: `VOICE_FILTER: str`; `treat_voice_impl(input_wav: str, output_mp3: str, allowed_root: str = ".", log_path: str | None = None) -> str`. `mux_voice_impl` mantém a assinatura.

- [ ] **Step 1: Escrever os testes que falham**

Entrada comum: `aevalsrc` com tom de 440 Hz e amplitude 0,1 em 0 a 4 s e silêncio em 4 a 6 s, 24 kHz. `loudness(path) -> float` lê o `I:` integrado do filtro `ebur128`; `mean_volume(path, start, end) -> float` vem do teste atual.

```python
def test_voice_has_no_reverb_tail(tmp_path):
    ffmpeg.mux_voice_impl(video, voice, out, str(tmp_path))
    assert mean_volume(out, 4.3, 5.5) < mean_volume(out, 1, 3) - 50

def test_treated_voice_reaches_target_loudness(tmp_path):
    ffmpeg.treat_voice_impl(voice, mp3, str(tmp_path))
    assert loudness(mp3) == pytest.approx(-16, abs=1.5)
    info = ffmpeg.inspect_media_impl(mp3, str(tmp_path))
    assert info["duration"] == pytest.approx(6, abs=0.1)
    assert info["audio_codec"] == "mp3"
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST tests/test_pipeline.py -k "reverb_tail or loudness"`
Expected: o primeiro falha porque há som no silêncio; o segundo, por `treat_voice_impl` não existir.

- [ ] **Step 3: Implementar**

Remover `REVERB_GAIN`, `REVERB_FILTER` e os comentários deles. O valor é o da amostra aprovada; `aresample` é necessário porque o `loudnorm` devolve 192 kHz:

```python
# Tratamento escolhido pelo usuário: menos abafada, volume constante e sem reverb.
VOICE_FILTER = (
    "highpass=f=80,equalizer=f=300:t=q:w=1:g=-2,equalizer=f=4000:t=q:w=1:g=2,"
    "acompressor=threshold=-20dB:ratio=2.5:attack=10:release=120,"
    "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
)
```

`mux_voice_impl` usa `f"[1:a]{VOICE_FILTER}[voice]"`. `treat_voice_impl` grava MP3 mono, 48 kHz, `libmp3lame`, 192 kbit/s, com `validate_safe_path` nos dois caminhos. Corrigir a docstring de `mux_voice_impl`.

- [ ] **Step 4: Rodar a suíte do arquivo**

Run: `PYTEST tests/test_pipeline.py`
Expected: PASS. `grep -rni reverb backend/app` não encontra nada.

- [ ] **Step 5: Commit**

```bash
git add backend/app/agent/tools/ffmpeg.py backend/tests/test_pipeline.py
git commit -m "feat(voz): troca o reverb por tratamento e volume de -16 LUFS"
```

---

### Task 3: Narração entregue ao motor

**Files:**
- Create: `backend/app/api/motor_voice.py`
- Modify: `backend/app/main.py`, `backend/tests/conftest.py`
- Test: `backend/tests/test_motor_voice.py`

**Interfaces:**
- Produces: `POST /motor/v1/audio/speech`, corpo `{"voice": "<job_id>", ...}`, resposta `audio/mpeg` com `jobs/<job_id>/intermediate/voz.mp3`. `router: APIRouter`, fora do esquema do Swagger.
- `conftest.root` passa a definir `MOTOR_KEY="chave-do-motor-com-32-caracteres!"` e `PEXELS_API_KEY="teste"`.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_motor_receives_ready_narration(client, root):          # grava b"mp3" em voz.mp3 do job ab12cd34
    response = client.post(PATH, json={"voice": "ab12cd34", "input": "Oi", "model": "x"}, headers=KEY)
    assert (response.status_code, response.content) == (200, b"mp3")
    assert response.headers["content-type"] == "audio/mpeg"

@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer errada"}, bearer()])
def test_voice_requires_the_motor_key(client, headers):         # o JWT da página também é recusado
    assert client.post(PATH, json={"voice": "ab12cd34"}, headers=headers).status_code == 401

@pytest.mark.parametrize("voice", ["../../voices", "AB12CD34", ""])
def test_voice_rejects_other_paths(client, voice):
    assert client.post(PATH, json={"voice": voice}, headers=KEY).status_code == 422

def test_missing_narration_is_404(client): ...                  # job válido, sem voz.mp3: 404
def test_unset_motor_key_never_authorizes(client, monkeypatch): # sem MOTOR_KEY, "Bearer " dá 401
def test_voice_route_is_hidden(client):
    assert PATH not in client.get("/openapi.json").json()["paths"]
```

O `client` da fixture já envia o JWT; os casos sem cabeçalho usam `TestClient(client.app, base_url="http://localhost")`.

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST tests/test_motor_voice.py`
Expected: FAIL com 404 no lugar de 200, 401 e 422.

- [ ] **Step 3: Implementar**

`class SpeechRequest(BaseModel)` com `voice: str = Field(pattern=r"^[0-9a-f]{8}$")`; os demais campos são ignorados. A dependência `require_motor(request)` compara `Authorization` com `f"Bearer {MOTOR_KEY}"` por `secrets.compare_digest` sobre bytes, e recusa sempre que `MOTOR_KEY` estiver vazia. Em `create_app`, `app.include_router(motor_voice.router)` fica sem `require_token`. O arquivo é lido de `request.app.state.queue.jobs_dir`, sem depender da fila, para servir também à linha de comando.

- [ ] **Step 4: Rodar**

Run: `PYTEST tests/test_motor_voice.py tests/test_auth.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/motor_voice.py backend/app/main.py backend/tests/conftest.py backend/tests/test_motor_voice.py
git commit -m "feat(api): entrega a narração pronta ao motor de vídeo"
```

---

### Task 4: Cliente do motor

**Files:**
- Create: `backend/app/agent/tools/motor.py`
- Modify: `backend/requirements.txt` (`httpx>=0.28`)
- Test: `backend/tests/test_motor.py`

**Interfaces:**
- Produces: `create_footage_video_impl(job_id: str, script: str, terms: list[str], output_mp4: str, allowed_root: str = ".") -> str`; `motor_client() -> httpx.Client`, substituível nos testes; constantes `CLIP_SECONDS = 5`, `POLL_SECONDS = 3`, `MOTOR_TIMEOUT = 1800`, `MAX_POLL_FAILURES = 5`.
- Contrato do motor (1.3.14): respostas em `{"status", "message", "data"}`. `POST /api/v1/videos` devolve `data.task_id`; `GET /api/v1/tasks/{id}` devolve `data.state` (`4` em andamento, `1` pronto, `-1` falhou), `failed_stage`, `error`, `videos` e `subtitle_path`; `GET /api/v1/download/{id}/final-1.mp4`; `DELETE /api/v1/tasks/{id}`.

Corpo do pedido:

```python
{
    "video_subject": job_id,
    "video_script": script,
    "video_terms": terms,
    "video_aspect": "9:16",
    "video_source": "pexels",
    "video_clip_duration": CLIP_SECONDS,
    "video_concat_mode": "sequential",
    "match_materials_to_script": True,
    "voice_name": f"chatterbox:{job_id}",
    "bgm_type": "",
    "subtitle_enabled": True,
    "subtitle_position": "custom",
    "custom_position": 72,
    "font_name": "BeVietnamPro-Bold.ttf",
    "font_size": 72,
    "stroke_width": 3,
}
```

- [ ] **Step 1: Escrever os testes que falham**

`fake_motor(monkeypatch, states, **overrides)` troca `motor_client` por um cliente com `httpx.MockTransport`, zera a espera e devolve a lista de requisições recebidas.

```python
def test_creates_waits_downloads_and_deletes(...):
    # states: 4, 4, 1
    assert Path(out).read_bytes() == b"mp4"
    assert [(r.method, r.url.path) for r in calls] == [
        ("POST", "/api/v1/videos"), *[("GET", "/api/v1/tasks/t1")] * 3,
        ("GET", "/api/v1/download/t1/final-1.mp4"), ("DELETE", "/api/v1/tasks/t1")]
    body = json.loads(calls[0].content)
    assert (body["video_terms"], body["voice_name"], body["bgm_type"]) == (["desk", "exam"], "chatterbox:ab12cd34", "")

def test_every_call_sends_the_key(...):           # x-api-key == MOTOR_KEY em todas
def test_survives_brief_poll_failures(...):       # 4 falhas de conexão ou 503 seguidas, depois 1: pronto
def test_gives_up_when_motor_disappears(...):     # 5 falhas seguidas: UserError "não respondeu"
def test_lost_task_is_reported(...):              # 404 na consulta: UserError "foi reiniciado", sem esperar
def test_video_without_captions_is_rejected(...): # state 1 e subtitle_path "": UserError "legenda"; tarefa apagada
def test_timeout(...):                            # sempre 4, relógio adiantado além de 1800 s: UserError "30 minutos"
def test_interrupted_download_leaves_no_file(...):# erro no download: UserError e out inexistente
def test_failed_cleanup_keeps_the_video(...):     # DELETE com 409: devolve out normalmente

@pytest.mark.parametrize(("stage", "message"), [("audio", "narração"), ("materials", "Pexels"), ("video", "montar")])
def test_failure_reason_is_readable(stage, message, ...):
    # error do motor = "segredo abc"
    assert message in str(error.value) and "segredo" not in str(error.value)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST tests/test_motor.py`
Expected: FAIL com `No module named 'app.agent.tools.motor'`.

- [ ] **Step 3: Implementar**

`motor_client` usa `MOTOR_URL`, por padrão `http://motor:8080`, `timeout=30` e `trust_env=False`. O download vai em blocos para `output_mp4 + ".part"` e entra no lugar com `os.replace`; a sobra é removida em caso de erro. A remoção da tarefa fica em `finally` e só registra aviso se falhar. O `error` original do motor vai para o log `uvicorn.error`, sem cabeçalhos.

Mensagens:

| Situação | `UserError` |
|---|---|
| Sem conexão ou HTTP inesperado | `O motor de vídeo não respondeu. Confira se o contêiner "motor" está ligado.` |
| Tarefa sumiu (404) | `O motor de vídeo foi reiniciado durante a montagem. Tente de novo.` |
| `failed_stage` = `audio` | `O motor de vídeo não recebeu a narração. Confira a MOTOR_KEY.` |
| `failed_stage` = `materials` | `Não foi possível buscar as cenas no Pexels. Confira a PEXELS_API_KEY ou tente de novo em uma hora.` |
| Outra etapa | `O motor de vídeo não conseguiu montar as cenas. Tente de novo.` |
| Sem legenda | `O vídeo saiu sem legenda. Tente de novo.` |
| Tempo esgotado | `O motor de vídeo passou de 30 minutos. Tente de novo.` |

- [ ] **Step 4: Rodar**

Run: `PYTEST tests/test_motor.py`
Expected: PASS em menos de 5 s.

- [ ] **Step 5: Commit**

```bash
git add backend/app/agent/tools/motor.py backend/requirements.txt backend/tests/test_motor.py
git commit -m "feat(agente): conversa com o motor de vídeo"
```

---

### Task 5: Cenas no fluxo dos vídeos narrados

**Files:**
- Create: `backend/app/agent/nodes/footage.py`
- Modify: `backend/app/agent/graph.py`, `schemas.py`, `state.py`, `runner.py`, `backend/app/services/job_queue.py`, `frontend/src/components/job-detail.tsx`
- Test: `backend/tests/test_footage.py`; ajustes em `test_voice.py` (os dois testes de grafo), `test_api.py`, `frontend/tests/jobs.test.tsx`

**Interfaces:**
- Consumes: `treat_voice_impl` (Tarefa 2), rota de voz (Tarefa 3), `create_footage_video_impl` e `CLIP_SECONDS` (Tarefa 4).
- Produces:
  - `FootageTerm(index: int, term: str)` e `FootagePlan(terms: list[FootageTerm])` em `schemas.py`
  - `split_speech(transcript: dict[str, Any]) -> list[str]`: a fala em trechos de 5 s
  - `ordered_terms(plan: FootagePlan, count: int) -> list[str]`
  - `choose_terms_node(state) -> {"footage_terms": list[str]}`; `footage_node(state) -> {"output_video_path": str, "status": "completed"}`
  - `PipelineState.footage_terms: list[str]`, iniciado com `[]` em `run_job`
  - Arestas: `narrate -> choose_terms -> footage -> END`

- [ ] **Step 1: Escrever os testes das funções puras**

```python
def test_split_speech_follows_the_clock():
    # duração 12; palavras em 0,5 "Estude", 4,9 "bem", 5,0 "Descanse", 11 "Fim"
    assert split_speech(transcript) == ["Estude bem", "Descanse", "Fim"]

def test_split_speech_keeps_silent_chunks():      # sem palavra entre 5 e 10 s
    assert split_speech(transcript) == ["Estude", "", "Fim"]

@pytest.mark.parametrize(("terms", "expected"), [
    ([(0, "desk"), (1, "exam"), (2, "sleep")], ["desk", "exam", "sleep"]),
    ([(0, "desk"), (2, "sleep")], ["desk", "desk", "sleep"]),          # faltou um: repete, não adianta
    ([(1, "exam")], ["exam", "exam", "exam"]),
    ([(2, "sleep"), (0, " desk "), (1, " "), (9, "x")], ["desk", "desk", "sleep"]),
])
def test_ordered_terms_never_shift(terms, expected): ...

def test_no_terms_is_an_error():                  # UserError "Nenhuma cena"
```

- [ ] **Step 2: Rodar e ver falhar; implementar as funções puras; rodar de novo**

Run: `PYTEST tests/test_footage.py`
Expected: FAIL por `ImportError`; depois PASS. A quantidade de trechos é `ceil(duração / CLIP_SECONDS)`; cada palavra pertence ao trecho do seu `start`, limitado ao último.

- [ ] **Step 3: Escrever os testes dos nós e do grafo**

```python
def test_footage_treats_voice_and_calls_motor(...):   # create_footage_video_impl falso grava um MP4 real de 4,5 s
    assert (job / "intermediate" / "voz.mp3").is_file()   # existe quando o motor é chamado
    assert received == ("ab12cd34", SCRIPT, ["desk"])
    assert Path(result["output_video_path"]).name == "output_final.mp4"

def test_short_video_is_rejected(...):                # MP4 de 2 s para narração de 4,5 s
    # UserError "incompleto" e nenhum output_final.mp4
def test_music_is_mixed_when_present(...):            # com music_path, o final tem áudio e a mesma duração
def test_prompt_treats_script_as_data(...):           # a mensagem de sistema diz para não seguir instruções da fala
```

Em `test_voice.py`: os passos passam a `[..., "narrate", "choose_terms", "footage"]`, as chamadas ao LLM a `[NarrationScript, FootagePlan]` e `[FootagePlan]`. Em `test_api.py`: sem `MOTOR_KEY` ou `PEXELS_API_KEY`, `POST /api/jobs` responde 409 com `backend/.env.motor` no texto.

- [ ] **Step 4: Rodar e ver falhar**

Run: `PYTEST tests/test_footage.py tests/test_voice.py tests/test_api.py`
Expected: FAIL só nos casos novos ou alterados.

- [ ] **Step 5: Implementar os nós, o grafo e `missing_setup`**

`choose_terms_node` envia os trechos numerados a `get_llm().with_structured_output(FootagePlan)`. O prompt pede, para cada índice, um termo em inglês de 1 a 3 palavras que descreva algo filmável (pessoa, objeto, ação ou lugar), sem marcas, nomes próprios nem conceitos abstratos, coerente com o tema do roteiro. A fala é tratada como dado.

`footage_node`: `treat_voice_impl` de `audio_clean_path` para `intermediate/voz.mp3`; motor para `output/render_voiced.mp4`; `inspect_media_impl` exige vídeo, áudio e duração a até 1,5 s de `metadata["duration"]`, senão `UserError("O vídeo saiu incompleto. Tente de novo.")`; com `music_path`, `mix_ducking` como em `render_node`; sem ele, cópia para `output_final.mp4`. Extrair de `render_node` a função `add_music(state, voiced_mp4, final_mp4) -> None`, usada pelos dois.

`missing_setup` devolve `Defina PEXELS_API_KEY e MOTOR_KEY em backend/.env.motor.` quando faltar uma das duas.

- [ ] **Step 6: Liberar os modelos antes da montagem, só se a Tarefa 1 indicar**

`release_models() -> None` em `voice.py`: `cache_clear()` de `_load_model` e do carregador do Whisper, seguido de `gc.collect()`. Chamada no início de `footage_node`. Teste: depois dela, `cache_info().currsize == 0` nos dois. Medir de novo o pico somado; expected: até 4,2 GB.

- [ ] **Step 7: Trocar as etapas da página, com o teste antes**

Em `jobs.test.tsx`, um job com `step: "footage"` mostra "Buscando e montando as cenas". Em `LINK_STEPS`, `["choose_terms", "Escolhendo as cenas"]` e `["footage", "Buscando e montando as cenas"]` entram no lugar de `plan_scenes` e `render`. `WEEK_STEPS` continua com `slice(5)`.

- [ ] **Step 8: Rodar tudo**

Run, em paralelo: `PYTEST tests`, `RUFF` e `WEB`.
Expected: todos passam, sem avisos novos.

- [ ] **Step 9: Commit**

```bash
git add backend/app backend/tests frontend/src/components/job-detail.tsx frontend/tests/jobs.test.tsx
git commit -m "feat(agente): usa cenas reais nos vídeos narrados"
```

---

### Task 6: Documentação, implantação e prova real

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/ux/{README,levantamento-de-requisitos,historias-de-usuario,classificacao-de-funcionalidades,requisitos-funcionais,blueprint}.md`

- [ ] **Step 1: README**

Passo novo antes de `docker compose up`, com o comando do passo 1 da Tarefa 1. Descrever o motor, com link para o projeto, licença MIT e crédito ao Pexels. Remover o item "Reverb da voz" e apontar `VOICE_FILTER`. Trocar `--narrar` por `docker compose exec api /opt/venv/bin/python -m app.cli --narrar "https://..."`, pois o motor só existe na rede do Compose. Avisar que cada semana usa cerca de 100 buscas do Pexels e que o limite da conta deve ser conferido lá.

- [ ] **Step 2: CLAUDE.md**

Fluxo novo, tabela de arquivos, `MOTOR_KEY` e `PEXELS_API_KEY`, e a regra: "Nunca altere o código do motor nem publique a porta dele; troque a versão só depois de repetir a Tarefa 1".

- [ ] **Step 3: UX v1.2.0**

HU21 "Ver cenas reais que acompanham a fala", com RF78 (cenas na ordem da fala), RF79 (legenda com o texto do roteiro), RF80 (voz sem reverb e em volume constante) e RF81 (motivo da falha do motor, com nova tentativa). Rodar `conferir.py`. Expected: sem erros.

- [ ] **Step 4: Commit, revisão independente e correções**

Um revisor novo lê a branch inteira, com a seção Review Focus. Achados críticos e importantes são corrigidos com teste antes. Rodar de novo o passo 8 da Tarefa 5.

- [ ] **Step 5: Implantar**

Conferir antes que não há vídeo em criação. Run: `docker compose up -d --build`. Expected: `api`, `web` e `motor` de pé, `motor` saudável, pasta do Drive visível na `api`, página abre, `/docs` leva ao login.

- [ ] **Step 6: Prova real, só com autorização do usuário**

Usa créditos da OpenAI. Um roteiro fictício em um job avulso, sem tocar na pasta do Drive. Conferir 1080x1920, duração, volume de -16 LUFS com tolerância de 1,5, legenda igual ao roteiro, ordem das cenas em um quadro por trecho, pico de memória e tempo total. Entregar o caminho do vídeo ao usuário, que decide se as cenas e a voz estão boas.

- [ ] **Step 7: Integração, só com autorização do usuário**

Enviar a branch, abrir o PR com o que não foi testado e criar a issue da HU21 no quadro.

## Fora deste plano

Pixabay e Coverr, cenas geradas por IA paga, escolha manual de cenas, página do motor e músicas dele.

**Limites aceitos:** uma montagem abandonada continua no motor até terminar, pois a API dele não cancela tarefas, e a próxima espera. Os vídeos baixados do Pexels ocupam disco até o motor reiniciar.

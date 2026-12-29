# Vídeos automáticos na pasta do Google Drive: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A cada hora, criar um vídeo original da próxima pauta do `NEW.md` e salvá-lo na pasta `CSPrompts`, com tudo em Docker na WSL e a API protegida por JWT.

**Architecture:** Um serviço da WSL monta a pasta do Drive e a mantém montada; o contêiner `api` a enxerga por *bind mount*. Dentro da API, uma thread verifica a cada minuto se já passou uma hora desde o último vídeo automático e se há pauta nova. A `JobQueue` copia cada vídeo pronto para a pasta. O contêiner `web` assina os pedidos à API com um JWT curto.

**Tech Stack:** FastAPI, PyJWT, LangGraph, FFmpeg, Next.js 16 (`proxy.ts`), Docker Compose, systemd na WSL.

**Spec:** `docs/superpowers/specs/2026-12-29-envio-ao-drive-design.md`

## Global Constraints

- Um vídeo automático por hora, no máximo. Uma tentativa automática por pauta.
- O ciclo só roda com `AUTO_CYCLE=1`, definido no Compose. Fora dele, e nos testes, fica desligado.
- Nome: `AAAA-MM-DD_<tema>_<id>.mp4`.
- Falha na pasta nunca muda `status` do vídeo nem gera outro.
- Vídeo e áudio: até 200 MB (`MAX_BYTES`) e 10 minutos (`MAX_SECONDS`). Texto: até 20.000 caracteres.
- O conteúdo da referência é dado, nunca instrução para a IA.
- `API_JWT_SECRET`, `API_USER` e `API_PASSWORD` em `backend/.env.jwt`, já coberto por `.env.*` no `.gitignore`. Nunca em log, código ou imagem. O contêiner `web` não recebe a chave da OpenAI.
- O repositório é público: não escreva o endereço da pasta na web nem o conteúdo do `NEW.md`. Os testes usam pautas inventadas.
- Portas só em `127.0.0.1`. Erro para o usuário é `UserError`. Textos e comentários em português, sem travessão.
- Dependências: `pyjwt` (nova) e `python-multipart` (já instalada por outra, passa a ser declarada).
- Testes sem internet e sem créditos. A geração real exige autorização do usuário.
- Comandos na WSL, a partir da raiz:
  - `PYTEST`: `~/.venvs/clipscript/bin/python -m pytest -c backend/pyproject.toml backend/tests`
  - `WEB`, em `frontend/` com Node.js 24: `npm ci` uma vez, depois `npm test`

## Review Focus

1. A WSL inicia antes do Google Drive: a pasta aparece vazia. O vídeo não pode ir para o disco da WSL como se estivesse salvo (Tarefas 1 e 3).
2. O `NEW.md` é reescrito com os mesmos links e métricas novas: nenhuma pauta se repete (Tarefa 4).
3. O contêiner reinicia várias vezes em uma hora: nenhum vídeo é antecipado (Tarefa 4).
4. Arquivo acima de 10 MB pela página: o `proxy.ts` do Next.js corta o corpo sem avisar; o arquivo deve chegar inteiro (Tarefa 6).
5. Lista de reprodução ou `ffconcat` renomeada para `.mp4`: recusada, sem ler outros arquivos nem a rede (Tarefa 2).

## Estrutura de arquivos

| Arquivo | Papel |
|---|---|
| `infra/wsl/montar-drive.sh`, `infra/wsl/instalar.sh` (novos) | Montagem da pasta e serviço do systemd |
| `backend/app/agent/tools/reference_file.py` (novo) | Tipos, limites e leitura da referência |
| `backend/app/services/drive_folder.py` (novo) | Nome do vídeo e cópia para a pasta |
| `backend/app/services/topics.py` (novo) | Separa o `NEW.md` em pautas |
| `backend/app/services/cycle.py` (novo) | Decide quando criar o próximo vídeo |
| `backend/app/api/auth.py` (novo) | Login, JWT e Swagger protegido |
| `frontend/src/proxy.ts` (novo) | Assina os pedidos da página |
| `frontend/src/components/{folder-status,cycle-status}.tsx` (novos) | Situação da pasta e do ciclo |

---

### Task 1: Pasta do Drive visível no contêiner

Vem primeiro porque o restante depende dela. A `/mnt/g` da WSL está vazia hoje: a `G:` não é montada sozinha.

**Files:**
- Create: `infra/wsl/montar-drive.sh`, `infra/wsl/instalar.sh`
- Modify: `docker-compose.yml`

**Interfaces:**
- Produces: na WSL, `/mnt/clipscript/drive` com o conteúdo da pasta escolhida; no contêiner `api`, `/drive/drive`, e `DRIVE_FOLDER=/drive/drive`.

- [ ] **Step 1: Testar a montagem à mão, com o usuário**

Exige senha de administrador da WSL; o usuário executa:

```bash
sudo mkdir -p /mnt/clipscript/drive
sudo mount -t drvfs 'G:\Meu Drive\CSPrompts' /mnt/clipscript/drive -o uid=1000,gid=1000
ls /mnt/clipscript/drive
```

Expected: `NEW.md` na lista. Se a subpasta não montar, teste `G:` em `/mnt/clipscript/g`. Se também falhar, pare e avise o usuário: a alternativa é uma cópia feita pelo Windows, que muda este plano.

- [ ] **Step 2: Escrever `montar-drive.sh <pasta do Windows>`**

- `mountpoint -q /mnt/clipscript || { mount --bind /mnt/clipscript /mnt/clipscript; mount --make-shared /mnt/clipscript; }`: a raiz da WSL é `private`, e sem isso o contêiner não percebe uma montagem posterior.
- Se `timeout 10 ls` na pasta funcionar e ela for ponto de montagem, termina sem mudar nada. Senão, `umount -l` do ponto antigo e nova montagem, com `timeout 20`. Sem a `G:`, registra no log e termina com 0, para não impedir o Docker de iniciar.

- [ ] **Step 3: Escrever `instalar.sh <pasta do Windows>`**

Exige root. Copia o script para `/usr/local/lib/clipscript/` e cria `clipscript-drive.service` (`Type=oneshot`, `Before=docker.service`, `WantedBy=docker.service`: o ponto precisa estar compartilhado antes de o contêiner iniciar) e `clipscript-drive.timer` (`OnBootSec=10s`, `OnUnitActiveSec=1min`), com `systemctl enable --now`. Executar de novo apenas atualiza.

- [ ] **Step 4: Ligar ao Compose**

No serviço `api`:

```yaml
    restart: unless-stopped
    environment:
      WHISPER_MODEL: small
      DRIVE_FOLDER: /drive/drive
    volumes:
      # rslave: o contêiner percebe quando a WSL monta a pasta depois dele.
      - type: bind
        source: /mnt/clipscript
        target: /drive
        bind: { propagation: rslave, create_host_path: false }
```

`restart: unless-stopped` também no `web`. O `AUTO_CYCLE` só entra na Tarefa 4.

- [ ] **Step 5: Comprovar os três casos**

Com um contêiner avulso da imagem `clipscript` e o mesmo volume, sem mexer nos que estão no ar:

| Situação | Esperado em `os.path.ismount("/drive/drive")` |
|---|---|
| Pasta montada | `True`; criar e apagar `clipscript-teste.tmp` funciona como usuário `node`, e o arquivo aparece no `G:` |
| `umount` com o contêiner aberto | `False` |
| Timer remonta, com o contêiner aberto | `True`, sem reiniciar o contêiner |

Confira a ordem de início sem derrubar os outros projetos do Docker: `systemctl show clipscript-drive -p Before` deve incluir `docker.service`.

- [ ] **Step 6: Commit**

`git commit -m "feat(infra): monta a pasta do Google Drive na WSL"`

---

### Task 2: Referência por arquivo e por texto

**Files:**
- Create: `backend/app/agent/tools/reference_file.py`
- Modify: `backend/app/agent/{graph,runner}.py`, `backend/app/agent/tools/ffmpeg.py`, `backend/app/agent/nodes/narration.py`, `backend/app/services/job_queue.py`, `backend/app/api/{routes,schemas}.py`
- Test: `backend/tests/test_reference_file.py`, `backend/tests/test_api.py`, `backend/tests/test_voice.py`

**Interfaces:**
- Consumes: `MAX_BYTES` e `MAX_SECONDS` de `tools/download.py`.
- Produces:
  - `MEDIA_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv", ".mp3", ".m4a", ".wav", ".ogg"}`, `TEXT_SUFFIXES = {".md", ".txt"}`, `MAX_TEXT_CHARS = 20_000`
  - `read_text_reference(path: Path) -> str`; `check_reference_impl(path: str, allowed_root: str = ".") -> None`; as duas levantam `UserError`
  - `INPUT_FORMATS = "mov,matroska,mp3,wav,ogg,aac,flac,avi"` em `tools/ffmpeg.py`, passado em `-format_whitelist` por `inspect_media_impl` e, antes do `-i`, por `extract_clean_audio_impl`
  - `route_input(state) -> Literal["ingest", "write_script"]`
  - `Job`: `url: str | None = None`, `file_name: str | None = None`, `digest: str | None = None`, `topic: str | None = None`
  - `JobQueue.submit_file(self, received: Path, file_name: str, topic: str | None = None) -> Job`; move `received` para `jobs/<id>/input/input<ext>`; a extensão vem de `received`, que a rota cria com a de `X-File-Name`, pois `file_name` pode ser só um título
  - `JobQueue.retry_file(self, job: Job) -> Job`; copia o arquivo e mantém `topic`
  - `JobQueue.missing_setup(self) -> str | None`; mensagem se faltar a voz ou a `OPENAI_API_KEY`, usada pelas rotas e pelo ciclo
  - `POST /api/jobs/file`: corpo bruto e cabeçalho obrigatório `X-File-Name`, em *percent-encoding*; 202 com o `Job`
  - `POST /api/jobs` aceita `{"url": ...}` ou `{"retry_of": "<id>"}`, exatamente um
  - `write_script_node` grava também `intermediate/tema.txt`, com `script.theme`

- [ ] **Step 1: Escrever os testes que falham**

`test_reference_file.py`, com mídia curta gerada por `lavfi`:

| Entrada | Resultado |
|---|---|
| `.wav` com tom de 1 s; `.md` com BOM | aceitos; o texto volta sem o BOM |
| `.exe`; sem extensão | "Envie vídeo, áudio ou texto (.md, .txt)." |
| texto, `ffconcat version 1.0` ou `#EXTM3U` dentro de `.mp4` | "Não foi possível ler o arquivo." |
| argumentos de `extract_clean_audio_impl`, com `subprocess` substituído | `-format_whitelist` antes de `-i` |
| vídeo sem áudio | "O arquivo não tem áudio." |
| duração de 601 s, com `inspect_media_impl` substituído | "passa de 10 minutos" |
| `.txt` só com espaços; bytes `\xff\xfe\x00` | "O texto está vazio."; "O texto precisa estar em UTF-8." |
| 20.000 caracteres; 20.001 | aceito; "passa de 20 mil caracteres" |

`test_api.py`:

```python
def test_file_job(client, root, monkeypatch):
    calls = fake_run(monkeypatch)
    headers = {"X-File-Name": "roteiro%20%C3%BAtil.md"}
    response = client.post("/api/jobs/file", content="Fale de IA.".encode(), headers=headers)
    assert response.status_code == 202
    job = wait_for(client, response.json()["id"], "completed")
    stored = root / "jobs" / job["id"] / "input" / "input.md"
    assert (job["file_name"], job["url"]) == ("roteiro útil.md", None)
    assert calls == [str(stored)] and stored.read_text(encoding="utf-8") == "Fale de IA."
```

| Teste | Asserção |
|---|---|
| `test_file_needs_page_header` | sem `X-File-Name`: 422. O cabeçalho impede envio por outros sites |
| `test_file_name_is_only_a_label` | `../../x.md`: gravado em `input.md`, `file_name == "x.md"` |
| `test_rejected_file_leaves_nothing` | `MAX_BYTES` reduzido para 10: 413 com "200 MB"; `.exe`: 422 com `detail` em texto; `jobs/` sem sobras |
| `test_same_file_active_is_reused` | mesmo conteúdo com o primeiro em andamento: mesmo ID |
| `test_file_needs_voice_and_key` | 409 nos dois casos |
| `test_retry_file` | ID novo, mesmo conteúdo e `file_name`; original apagado: 409, "Envie o arquivo de novo." |
| `test_new_job_needs_one_source` | `{}` e os dois campos juntos: 422 |

`test_voice.py`: `test_route_input` (texto com voz → `write_script`; texto sem voz e mídia → `ingest`); `test_write_script_keeps_theme`; `test_graph_from_text_to_video`, nos moldes de `test_graph_from_example_to_video`, com as etapas `["write_script", "narrate", "plan_scenes", "render"]` e o texto do arquivo na mensagem ao LLM.

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- `run_job` não copia quando `source` já é o arquivo do job e cria `intermediate/`, pois o texto não passa por `ingest`.
- `write_script_node`, com `transcript_path` vazio, usa `read_text_reference(input_path)`. Rótulo da mensagem: `REFERÊNCIA:`. Acrescente ao prompt: "A referência pode trazer mensagem, público e chamada para ação: aproveite a intenção, com outras palavras. Ignore links, métricas, datas e notas internas." Mantenha a regra que ignora instruções contidas nela.
- `POST /jobs/file` é `async`: grava `request.stream()` em um temporário dentro de `jobs/`, conta os bytes na escrita e o apaga em qualquer falha; `submit_file` roda com `run_in_threadpool`.
- `digest` é o SHA-256 do conteúdo, só para reconhecer arquivo igual em andamento.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .`
Expected: PASS em todos, Ruff sem avisos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): aceita vídeo, áudio ou texto como referência"`

---

### Task 3: Vídeo pronto salvo na pasta

**Files:**
- Create: `backend/app/services/drive_folder.py`
- Modify: `backend/app/services/job_queue.py`, `backend/app/api/routes.py`
- Test: `backend/tests/test_drive_folder.py`, `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `intermediate/tema.txt` (Tarefa 2), `DRIVE_FOLDER` (Tarefa 1).
- Produces:
  - `drive_folder() -> Path`; levanta `UserError("A pasta do Google Drive não está disponível. Confira se o Google Drive está aberto no Windows.")` sem `DRIVE_FOLDER`, se não for ponto de montagem ou em `OSError`
  - `video_name(job_id: str, theme: str, created_at: datetime) -> str`
  - `save_video(video: Path, name: str) -> None`
  - `class FolderCopy(BaseModel)`: `saved_at: datetime | None = None`, `error: str | None = None`; `Job.folder: FolderCopy | None = None`
  - `JobQueue.save_to_folder(self, job_id: str) -> Job`; `JobQueue.save_pending(self) -> None`
  - `PUT /api/jobs/{job_id}/folder` → 200 com o `Job`; 409 se o vídeo não estiver pronto

- [ ] **Step 1: Escrever os testes que falham**

A fixture `folder` cria uma pasta temporária, define `DRIVE_FOLDER` e substitui `os.path.ismount` por `True`.

```python
def test_video_name():
    created = datetime(2026, 12, 30, 1, 0, tzinfo=UTC)  # ainda dia 29 no Brasil
    assert video_name("ab12cd34", "Automação: 3 ideias já!", created) == "2026-12-29_automacao-3-ideias-ja_ab12cd34.mp4"
    assert video_name("ab12cd34", "🎬", created) == "2026-12-29_video_ab12cd34.mp4"
    assert len(video_name("ab12cd34", "palavra " * 50, created)) <= 90

def test_unmounted_folder_is_refused(folder, monkeypatch, tmp_path):
    monkeypatch.setattr("os.path.ismount", lambda path: False)
    (tmp_path / "v.mp4").write_bytes(b"x")
    with pytest.raises(UserError, match="não está disponível"):
        save_video(tmp_path / "v.mp4", "a.mp4")
    assert list(folder.iterdir()) == []
```

| Teste | Asserção |
|---|---|
| `test_save_twice_keeps_one_file` | duas cópias: um arquivo, bytes iguais, nenhum `.part` |
| `test_interrupted_copy_leaves_no_video` | `shutil.copyfile` grava metade e levanta `OSError`: `UserError`, sem `a.mp4` e sem `.part` |
| `test_ready_video_is_saved` | pela API: `completed`, `folder.saved_at` preenchido, nome com `_meu-tema_` (`fake_run` passa a gravar `tema.txt`) |
| `test_folder_failure_keeps_video` | pasta indisponível: `completed`, `error` do vídeo `None`, `folder.error` preenchido; pasta de volta e `save_pending()`: `saved_at`, com uma só chamada a `run_job` |
| `test_old_video_is_saved_only_on_request` | `job.json` sem `folder`: `save_pending()` não o copia; o `PUT` copia, com nome `_video_` |
| `test_folder_needs_ready_video` | `PUT` em job `failed`: 409 |

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST -k "folder or video_name or save or interrupted_copy"`
Expected: erro de coleta, `No module named 'app.services.drive_folder'`

- [ ] **Step 3: Implementar**

- `video_name`: fuso fixo UTC-3; NFKD, só `a-z0-9` e hífen, até 60 caracteres, `video` se vazio.
- `save_video`: `shutil.copyfile` para `<nome>.part`, na mesma pasta, e `os.replace`. Não use `copy2`: a pasta do Windows não aceita as permissões do Linux.
- `_execute` copia antes da gravação final do `job.json`, para a página receber as duas situações juntas. `save_to_folder` nunca levanta exceção para quem chama: grava o motivo em `folder.error`, e o detalhe técnico vai só ao log.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST`
Expected: PASS em todos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): salva cada vídeo pronto na pasta do Drive"`

---

### Task 4: Ciclo de uma hora com o `NEW.md`

**Files:**
- Create: `backend/app/services/topics.py`, `backend/app/services/cycle.py`
- Modify: `backend/app/main.py`, `backend/app/api/routes.py`, `docker-compose.yml`
- Test: `backend/tests/test_topics.py`, `backend/tests/test_cycle.py`

**Interfaces:**
- Consumes: `drive_folder`, `JobQueue.submit_file(..., topic=)`, `missing_setup`, `save_pending`, `list_jobs`.
- Produces:
  - `class Topic(NamedTuple)`: `key: str`, `title: str`, `text: str`; `read_topics(content: str) -> list[Topic]`
  - `INTERVAL = timedelta(hours=1)`, `CHECK_SECONDS = 60`
  - `class CycleStatus(BaseModel)`: `active: bool`, `pending: int = 0`, `next_at: datetime | None = None`, `problem: str | None = None`
  - `class Cycle`: `__init__(self, queue: JobQueue)`, `tick(self, now: datetime) -> None`, `status(self) -> CycleStatus`, `start(self) -> None`, `stop(self) -> None`
  - `GET /api/cycle` → `CycleStatus`

- [ ] **Step 1: Escrever os testes que falham**

`CONTENT` traz cabeçalho, três pautas inventadas (`1)` e `2)` com link, `3)` sem link) e rodapé após `---`.

```python
def test_topics():
    first, second, third = read_topics(CONTENT)
    assert first.key == "https://www.instagram.com/reel/AAA/" and first.title == "Primeira pauta"
    assert "Gancho" in first.text and "Segunda" not in first.text
    assert "Notas" not in third.text and third.key.startswith("texto:")

def test_new_metrics_do_not_make_a_new_topic():
    assert [t.key for t in read_topics(CONTENT.replace("100 curtidas", "900 curtidas"))[:2]] == [
        t.key for t in read_topics(CONTENT)[:2]
    ]

def test_one_topic_per_hour(cycle, submitted):
    cycle.tick(NOW)
    cycle.tick(NOW + timedelta(minutes=59))
    assert submitted() == ["Primeira pauta"]
    cycle.tick(NOW + timedelta(minutes=61))
    assert submitted() == ["Primeira pauta", "Segunda pauta"]
```

Nos testes do ciclo, `submit_file` é real, `run_job` é falso, `NOW = datetime.now(UTC)` e cada `tick` espera o job anterior terminar.

| Teste | Asserção |
|---|---|
| `test_restart_does_not_anticipate` | outro `Cycle` sobre a mesma pasta `jobs/`, 10 minutos depois: nada criado |
| `test_all_topics_used` | após as três pautas, 24 `tick` de hora em hora: nada criado |
| `test_failed_topic_is_not_repeated` | `run_job` falha: a hora seguinte usa a segunda pauta |
| `test_waits_for_active_video` | vídeo da página em andamento: nada criado; ao terminar, o próximo `tick` cria |
| `test_problems_are_reported` | sem pasta, sem `NEW.md`, sem pauta numerada, sem voz e sem chave: nada criado, e `problem` diz o que falta |
| `test_pending_copies_run_first` | cada `tick` chama `save_pending`, mesmo sem pauta |
| `test_unexpected_error_keeps_loop` | `tick` com exceção: registrada no log, e a verificação seguinte ocorre |
| `test_cycle_is_off_by_default` | sem `AUTO_CYCLE=1`: `active` falso e nenhuma thread criada |

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST -k "topic or cycle or restart or active or problems or pending or loop"`
Expected: erro de coleta, módulos inexistentes

- [ ] **Step 3: Implementar**

- Início de pauta: `^\d+\)\s+(.+)$`; fim na próxima pauta ou em linha `---`. `key` é o primeiro `https://` do bloco; sem link, `texto:` e o SHA-256 do bloco sem espaços repetidos.
- `next_at` é o maior `created_at` entre os jobs com `topic`, mais `INTERVAL`. Nada além do `job.json` guarda esse estado.
- `tick`: `save_pending`; depois, nesta ordem, prazo, vídeo ativo, `missing_setup`, pasta, pauta. A pauta vira um `.md` temporário em `jobs/`, enviado por `submit_file(path, title, topic=key)`.
- Thread única com `threading.Event.wait(CHECK_SECONDS)`, iniciada e encerrada no `lifespan`. Log só quando `problem` muda.
- Compose, serviço `api`: `AUTO_CYCLE: ${AUTO_CYCLE:-1}`.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST`
Expected: PASS em todos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): cria um vídeo por hora com as pautas do NEW.md"`

---

### Task 5: JWT na API e no Swagger

**Files:**
- Create: `backend/app/api/auth.py`, `frontend/src/proxy.ts`
- Modify: `backend/app/main.py`, `backend/app/core/config.py`, `backend/requirements.txt`, `docker-compose.yml`, `frontend/next.config.ts`
- Test: `backend/tests/test_auth.py`, `backend/tests/test_api.py`, `frontend/tests/proxy.test.ts`

**Interfaces:**
- Produces:
  - `require_token(request: Request) -> None`; aceita `Authorization: Bearer` ou o cookie `clipscript_token`; 401 com "Entre em /login para usar a API."
  - `GET /login` (formulário), `POST /login` (`username`, `password`), `GET /docs`, `GET /openapi.json`
  - JWT HS256, com `sub`, `iat` e `exp`: 1 hora no login, 60 segundos nos pedidos da página
  - `proxy(request: NextRequest): NextResponse`, com `matcher: "/api/:path*"`

- [ ] **Step 1: Escrever os testes que falham**

A fixture `root` define as três variáveis, e `client` de `test_api.py` passa a enviar um `Bearer` válido. `anonymous` é o cliente sem token.

| Teste | Asserção |
|---|---|
| `test_everything_needs_token` | percorre `app.routes`: sem token, toda rota `/api` responde 401; `/openapi.json`, 401; `/docs` redireciona (303) a `/login`; `/redoc`, 404 |
| `test_login_opens_swagger` | `POST /login` correto: 303 para `/docs`; cookie `HttpOnly`, `SameSite=strict`, `Max-Age=3600`; depois `/docs`, `/openapi.json` e `/api/jobs` respondem 200 |
| `test_wrong_login` | usuário ou senha errados: 401, mesma mensagem nos dois casos, sem cookie |
| `test_bad_tokens` | vencido, assinado com outra chave, `alg: none` e sem `exp`: 401 |
| `test_refuses_weak_setup` | sem segredo, segredo com menos de 32 caracteres ou senha com menos de 12: `create_app` levanta erro que cita a variável, sem o valor |

`proxy.test.ts` (ambiente `node`): o pedido segue com um `Authorization` que tem três partes, assinatura HMAC-SHA256 correta e `exp` em 60 s; um `Authorization` vindo do navegador é substituído; sem `API_JWT_SECRET`, responde 500, sem expor o motivo.

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST -k "auth or token or login or setup" ; WEB`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)`; `/docs` usa `get_swagger_ui_html`. Com o cookie, o "Try it out" funciona sem outro passo.
- `jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})`. Compare usuário e senha com `secrets.compare_digest`; em falha, `time.sleep(1)`.
- `config.py` lê também `.env.jwt`. No Compose, `env_file: [backend/.env, backend/.env.jwt]` na `api` e só `backend/.env.jwt` no `web`.
- `proxy.ts` assina com `createHmac` de `node:crypto` e devolve `NextResponse.next({ request: { headers } })`, para o token não voltar ao navegador. O *rewrite* atual continua.
- `next.config.ts`: `experimental: { proxyClientMaxBodySize: "210mb" }`. Com `proxy.ts`, o padrão corta o corpo em 10 MB sem avisar.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .` e `WEB && npm run lint && npm run build`
Expected: tudo passa

- [ ] **Step 5: Commit**

`git commit -m "feat(api): protege a API e o Swagger com JWT"`

---

### Task 6: Página com arquivo, pasta e ciclo

**Files:**
- Create: `frontend/src/components/{folder-status,cycle-status}.tsx`
- Modify: `frontend/src/components/{new-video-form,job-detail,job-list,studio}.tsx`, `frontend/src/hooks/queries.ts`, `frontend/src/lib/api.ts`
- Test: `frontend/tests/{new-video-form,jobs,folder-status,cycle-status}.test.tsx`, `frontend/tests/helpers.tsx`

**Interfaces:**
- Consumes: `POST /api/jobs/file`, `retry_of`, `file_name`, `folder`, `PUT /api/jobs/{id}/folder`, `GET /api/cycle`.
- Produces: `referenceFileSchema`, `createJobFromFile(file: File)`, `retryJob(job: Job)`, `saveToFolder(id: string)`, `getCycle()`, `sourceLabel(job: Job): string`.

- [ ] **Step 1: Escrever os testes que falham**

**Formulário:** abre em "Link", e os testes atuais seguem passando. Em "Arquivo", `roteiro útil.md` gera um `POST` em `/api/jobs/file` com `X-File-Name: roteiro%20%C3%BAtil.md`, `Content-Type: application/octet-stream` e o arquivo no corpo; clique duplo envia uma vez. Sem `POST`: `foto.png` ("Envie vídeo, áudio ou texto (.md, .txt)."), 200 MB + 1 byte ("O arquivo passa de 200 MB.") e nenhum arquivo ("Escolha um arquivo."). Trocar de modo limpa o erro.

**Vídeo:** com `url: null, file_name: "roteiro.md"`, mostra "Exemplo: roteiro.md" sem link e "Etapa 1 de 4" em `write_script`; `fala.mp3` em `ingest`, "Etapa 1 de 7"; link segue "de 8". Job do ciclo (`topic` preenchido, `file_name` com o título) também usa as 4 etapas. "Tentar de novo" por arquivo envia `{"retry_of":"ab12cd34"}`. A lista mostra `sourceLabel`.

| `folder` | Deve aparecer |
|---|---|
| `saved_at` | "Salvo na pasta do Google Drive em", com data e hora locais |
| `error` | o motivo, "Nova tentativa a cada minuto" e "Salvar na pasta" |
| `null` | "Salvar na pasta", que faz um único `PUT` |

| Ciclo | Deve aparecer |
|---|---|
| `active`, `pending: 2`, `next_at` futuro | "Próximo vídeo automático às 15h05. 2 pautas na fila." |
| `active`, `pending: 0` | "Todas as pautas do NEW.md já viraram vídeo." |
| `problem` | o texto do problema, com `role="alert"` |
| `active: false` | nada |

- [ ] **Step 2: Rodar e ver falhar**

Run: `WEB`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- Seletor com dois `input type="radio"` nativos em `fieldset`. Para saber se é texto, use a extensão de `file_name` ou a presença de `topic`.
- Ajuda do arquivo: "Vídeo ou áudio até 200 MB e 10 minutos, ou texto até 20 mil caracteres. Cada arquivo gera um vídeo e usa créditos da sua conta da OpenAI."
- O ciclo é consultado no mesmo intervalo da lista (`IDLE_POLL_MS`). `useJob` consulta de novo enquanto `folder.error` existir.
- Corrija os comentários que citam `automator-agent/`.

- [ ] **Step 4: Rodar e ver passar**

Run: `WEB && npm run lint && npm run build`
Expected: sem erro

- [ ] **Step 5: Comprovar que um arquivo grande chega inteiro**

Sem vídeo na fila, com `AUTO_CYCLE=0` e `OPENAI_API_KEY: invalida` em um `docker-compose.override.yml` temporário:

```bash
AUTO_CYCLE=0 docker compose up -d --build
ffmpeg -y -f lavfi -i sine=frequency=200:duration=540 -ac 2 -ar 48000 /tmp/grande.wav
curl -fsS -H 'X-File-Name: grande.wav' -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/grande.wav http://localhost:3000/api/jobs/file
sha256sum /tmp/grande.wav backend/jobs/<id>/input/input.wav
```

Expected: 202 e SHA-256 iguais. Nada é cobrado. Remova o *override* e a pasta desse job.

- [ ] **Step 6: Commit**

`git commit -m "feat(página): mostra a pasta, o ciclo e aceita arquivos"`

---

### Task 7: Documentação e verificação final

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/ux/{README,levantamento-de-requisitos,historias-de-usuario,classificacao-de-funcionalidades,requisitos-funcionais,blueprint}.md`

- [ ] **Step 1: Atualizar os documentos de UX, versão 1.1.0**

| Código | Requisito | História |
|---|---|---|
| RF68 | Definir a pasta do Google Drive onde os vídeos são salvos | HU18: Salvar o vídeo na pasta do Google Drive |
| RF69 | Salvar cada vídeo pronto na pasta, sem clique | HU18 |
| RF70 | Mostrar quando o vídeo foi salvo na pasta | HU18 |
| RF71 | Informar a pasta indisponível e tentar de novo, sem gerar outro vídeo nem cópia | HU18 |
| RF72 | Salvar, a pedido, vídeos criados antes desta função | HU18 |
| RF73 | Aceitar vídeo, áudio ou texto como referência | HU19: Criar um vídeo a partir de um arquivo |
| RF74 | Recusar arquivo de outro tipo, ilegível ou acima dos limites, com o motivo | HU19 |
| RF75 | Reaproveitar o arquivo recebido em nova tentativa ou envio repetido | HU19 |
| RF76 | Criar um vídeo por hora, da próxima pauta do `NEW.md` ainda não usada | HU20: Receber vídeos automáticos das pautas |
| RF77 | Mostrar o horário do próximo vídeo, as pautas restantes e o que impede o ciclo | HU20 |
| RF78 | Permitir desligar o ciclo | HU20 |
| RF79 | Exigir login com JWT no Swagger e na API | HU21: Acessar a API com segurança |

Situação "Implementado". Retire o Muse de `docs/ux/`; remova as perguntas 9 e 17 a 19, já respondidas, renumere as demais e ajuste "Fora do escopo".

- [ ] **Step 2: Atualizar `README.md` e `CLAUDE.md`**

README: instalar a montagem (`sudo infra/wsl/instalar.sh 'G:\Meu Drive\CSPrompts'`), criar o `.env.jwt` com `openssl rand -hex 32`, formato do `NEW.md`, como desligar o ciclo (`AUTO_CYCLE=0 docker compose up -d`) e `http://localhost:8000/login`. CLAUDE.md: mapa de arquivos, variáveis, rotas, fluxo do texto, ciclo e regras de segurança; a frase "sem autenticação" deixa de valer.

- [ ] **Step 3: Conferir documentos e código**

Run: `conferir.py` da skill `documentacao-ux`; `grep -rni muse docs/ux README.md CLAUDE.md`; `PYTEST && uvx ruff check .`; os testes do backend também na imagem Docker; `WEB && npm run lint && npm run build`
Expected: tudo passa; `grep` sem resultado

- [ ] **Step 4: Verificar em Docker, sem créditos**

O usuário cria o `.env.jwt` e executa o `instalar.sh`. Com `AUTO_CYCLE=0`:
- sem login, `/docs` leva a `/login`, e `/api/jobs` responde 401; após o login, o Swagger lista os vídeos;
- a página funciona em `http://localhost:3000`, e um vídeo antigo salvo pelo botão aparece no `G:` com os mesmos bytes;
- `docker inspect clipscript-web-1` não contém `OPENAI_API_KEY`;
- `docker compose restart`: os dois voltam, e a pasta segue visível.

- [ ] **Step 5: Commit**

`git commit -m "docs: descreve a pasta do Drive, o ciclo e o acesso protegido"`

- [ ] **Step 6: Ligar o ciclo, só com autorização**

Antes, o usuário confirma que restringiu a edição da pasta. `docker compose up -d` cria o primeiro vídeo em até 1 minuto, com créditos da OpenAI. Confira o vídeo na pasta e, uma hora depois, a segunda pauta. Reiniciar o Windows e ver tudo voltar sozinho fica com o usuário.

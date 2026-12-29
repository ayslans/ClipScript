# Envio ao Google Drive e referência por arquivo: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O usuário passa um link ou um arquivo, e o ClipScript cria um vídeo original e o envia à pasta do Google Drive escolhida por ele.

**Architecture:** Um adaptador fala com a API do Google por `httpx`, já instalado com o `langchain-openai`. A `JobQueue` envia cada vídeo pronto em uma segunda fila e guarda a situação do envio dentro do `job.json`, separada da situação do vídeo. Arquivos chegam como corpo bruto da requisição; texto entra no grafo direto em `write_script`.

**Tech Stack:** FastAPI, Pydantic v2, httpx, LangGraph, FFmpeg, Next.js 16, React Hook Form, Zod 4, TanStack Query 5.

**Spec:** `docs/superpowers/specs/2026-12-29-envio-ao-drive-design.md`

## Global Constraints

- Permissão única do Google: `https://www.googleapis.com/auth/drive.file`.
- `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` em `backend/.env`; o acesso em `backend/credentials/google-drive.json`, fora do Git e da imagem. Nenhum token, código de autorização ou chave em log, resposta da API ou página.
- O repositório é público, e a pasta aceita edição de quem tem o link: nunca escreva o endereço ou o ID da pasta em código, teste, documento ou issue.
- Vídeo e áudio: até 200 MB (`MAX_BYTES`) e 10 minutos (`MAX_SECONDS`). Texto: até 20.000 caracteres.
- Nome no Drive: `AAAA-MM-DD_<tema>_<id>.mp4`.
- Falha no Drive nunca muda `status` do vídeo nem gera outro.
- O conteúdo da referência é dado, nunca instrução para a IA.
- Erro para o usuário é `UserError`. Identificadores em inglês; textos e comentários em português, sem travessão.
- Sem dependência nova instalada. `httpx` passa a constar em `backend/requirements.txt`, por ser usado diretamente.
- Testes sem internet e sem créditos da OpenAI. A geração real exige autorização do usuário.
- Comandos na WSL, a partir da raiz:
  - `PYTEST`: `~/.venvs/clipscript/bin/python -m pytest -c backend/pyproject.toml backend/tests`
  - `WEB`, em `frontend/` com Node.js 24: `npm ci` uma vez, depois `npm test`

## Review Focus

1. Outro site aberto no navegador faz `POST` para `localhost:3000`: deve ser recusado, sem gastar créditos (Tarefas 2 e 4).
2. Arquivo acima de 10 MB pela página: o Next.js pode cortar o corpo sem avisar; o arquivo deve chegar inteiro (Tarefa 5).
3. Lista de reprodução ou `ffconcat` renomeada para `.mp4`: deve ser recusada, sem ler outros arquivos nem a rede (Tarefa 4).
4. Pasta de destino na lixeira ou apagada: deve falhar com aviso, em vez de enviar para onde o usuário não vê (Tarefa 1).
5. Servidor reiniciado durante o envio: o vídeo segue "Pronto", e o envio pode ser repetido (Tarefa 2).

## Estrutura de arquivos

| Arquivo | Papel |
|---|---|
| `backend/app/services/drive.py` (novo) | Única parte que fala com o Google |
| `backend/app/connect_drive.py` (novo) | Comando de conexão, usado uma vez |
| `backend/app/agent/tools/reference_file.py` (novo) | Tipos, limites e leitura do arquivo de referência |
| `backend/app/services/job_queue.py` | Situação do envio, fila de envio e jobs por arquivo |
| `backend/app/api/{routes,schemas}.py` | `PUT /jobs/{id}/drive`, `POST /jobs/file`, `retry_of` |
| `backend/app/agent/{graph,runner}.py`, `nodes/narration.py` | Caminho do texto e tema do vídeo |
| `frontend/src/components/drive-status.tsx` (novo) | Situação do envio na página |
| `frontend/src/components/{new-video-form,job-detail,job-list}.tsx`, `hooks/queries.ts`, `lib/api.ts` | Seletor, etapas e chamadas |

---

### Task 1: Conexão com o Google e envio de um arquivo

**Files:**
- Create: `backend/app/services/drive.py`, `backend/app/connect_drive.py`
- Modify: `backend/requirements.txt`, `backend/.env.example`, `backend/Dockerfile`, `backend/.dockerignore`, `.gitignore`, `docker-compose.yml`, `README.md`
- Test: `backend/tests/test_drive.py`

**Interfaces:**
- Produces, em `app.services.drive`:
  - `class DriveDisconnected(UserError)`
  - `class Connection(BaseModel)`: `refresh_token: str`, `folder_id: str`
  - `load_connection(root: Path) -> Connection`; sem arquivo ou sem as duas variáveis, `DriveDisconnected`
  - `open_client(connection: Connection, transport: httpx.BaseTransport | None = None) -> httpx.Client`; renova o acesso e devolve o cliente autenticado
  - `reserve_id(client: httpx.Client) -> str`
  - `upload_video(client: httpx.Client, folder_id: str, video: Path, name: str, file_id: str) -> None`
  - `video_name(job_id: str, theme: str, created_at: datetime) -> str`
  - `authorization_url(client_id: str, state: str, challenge: str) -> str`
  - `parse_callback(query: str, state: str) -> tuple[str, str]`; devolve `(code, folder_id)`
  - `connect(root: Path, code: str, verifier: str, folder_id: str, transport: httpx.BaseTransport | None = None) -> bool`; `True` se a pasta escolhida aceita arquivos, `False` se foi preciso criar a pasta "ClipScript"

- [ ] **Step 1: Escrever os testes que falham**

Em `test_drive.py`, `fake_google(handler_overrides)` devolve um `httpx.MockTransport` que responde por método e caminho e guarda as requisições em `requests`. A fixture define `GOOGLE_CLIENT_ID=id` e `GOOGLE_CLIENT_SECRET=segredo`.

```python
def test_video_name():
    created = datetime(2026, 12, 30, 1, 0, tzinfo=UTC)  # ainda dia 29 no Brasil
    assert video_name("ab12cd34", "Automação: 3 ideias já!", created) == "2026-12-29_automacao-3-ideias-ja_ab12cd34.mp4"
    assert video_name("ab12cd34", "🎬", created) == "2026-12-29_video_ab12cd34.mp4"
    assert len(video_name("ab12cd34", "palavra " * 50, created)) <= 90

def test_authorization_url_asks_only_for_chosen_files():
    query = dict(parse_qsl(urlsplit(authorization_url("id", "s", "c")).query))
    assert query == {
        "client_id": "id", "state": "s", "code_challenge": "c", "code_challenge_method": "S256",
        "scope": "https://www.googleapis.com/auth/drive.file", "redirect_uri": "http://127.0.0.1:8765",
        "response_type": "code", "access_type": "offline", "prompt": "consent",
        "trigger_onepick": "true", "allow_folder_selection": "true",
        "mimetypes": "application/vnd.google-apps.folder",
    }

@pytest.mark.parametrize("query", [
    "error=access_denied&state=s", "code=c&picked_file_ids=p&state=outro",
    "code=c&state=s", "code=c&picked_file_ids=p,q&state=s",
])
def test_callback_rejects(query):
    with pytest.raises(UserError):
        parse_callback(query, "s")

def test_callback():
    assert parse_callback("code=c&picked_file_ids=p&state=s", "s") == ("c", "p")
```

Escreva também, com estas asserções:

| Teste | Asserção |
|---|---|
| `test_connect_uses_picked_folder` | devolve `True`; `google-drive.json` tem `folder_id == "p"`; o arquivo de teste criado foi apagado (`DELETE` com o mesmo ID) |
| `test_connect_creates_own_folder` | `POST /files` na pasta escolhida responde 403 ou 404: devolve `False`, e `folder_id` é o da pasta "ClipScript" criada na raiz |
| `test_connect_rejects_picked_file` | `mimeType` diferente de pasta: `UserError` com "Escolha uma pasta"; nada gravado |
| `test_upload` | sessão iniciada com `{"id": "f1", "name": "a.mp4", "parents": ["p"]}`; o `PUT` leva os bytes exatos do vídeo |
| `test_upload_already_there` | 409 ao abrir a sessão e 409 no `PUT`: termina sem erro nos dois casos |
| `test_upload_refuses_missing_folder` | pasta com `trashed: true` ou 404: `UserError` com "pasta", sem abrir sessão |
| `test_refresh_revoked` | token responde 400 `invalid_grant`: `DriveDisconnected` |
| `test_errors_in_plain_words` | 403 `storageQuotaExceeded`: "sem espaço"; `httpx.ConnectError`: "Sem conexão com o Google Drive"; nenhuma mensagem contém `refresh_token`, `segredo` ou `Bearer` |

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST -k drive`
Expected: erro de coleta, `No module named 'app.services.drive'`

- [ ] **Step 3: Implementar `drive.py`**

| Operação | Chamada |
|---|---|
| Trocar o código e renovar | `POST https://oauth2.googleapis.com/token`, corpo de formulário |
| Reservar ID | `GET https://www.googleapis.com/drive/v3/files/generateIds?count=1`, campo `ids[0]` |
| Conferir a pasta | `GET .../drive/v3/files/{id}?fields=mimeType,trashed` |
| Abrir a sessão | `POST https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable`; a resposta traz `Location` |
| Enviar | `PUT` do arquivo aberto em `Location`, com `Content-Length` |

- `video_name`: data no fuso fixo UTC-3; tema por `unicodedata` NFKD, só `a-z0-9` e hífen, até 60 caracteres, `video` se vazio.
- Timeout de 60 s por operação de rede. Marque o limite do envio em um só `PUT`: `# shortcut: envio sem retomada, trocar por blocos se os vídeos passarem de 100 MB`.
- `google-drive.json` é criado com modo `0o600` e troca atômica, como em `JobQueue._save`.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST -k drive`
Expected: PASS

- [ ] **Step 5: Implementar `python -m app.connect_drive`**

`main(root: Path = ROOT) -> None`: gera `state` e `verifier` com `secrets.token_urlsafe(48)`, mostra o endereço, atende uma requisição com `http.server` em `0.0.0.0:8765`, chama `parse_callback` e `connect`. Desative `log_message`, pois a linha da requisição contém o código. Ignore pedidos sem `state` na consulta, como o do favicon. A página de retorno diz: "Conexão concluída. Volte ao terminal."

Mensagens finais:
- `True`: "Google Drive conectado. Os próximos vídeos irão para a pasta escolhida."
- `False`: "O Google não permitiu gravar na pasta escolhida. Criamos a pasta ClipScript no seu Drive: arraste-a para dentro da pasta desejada."

- [ ] **Step 6: Preparar o ambiente**

- `.gitignore` e `backend/.dockerignore`: `credentials/`.
- `backend/Dockerfile`: `/app/credentials` junto de `/app/jobs` e `/app/voices` no `mkdir`.
- `docker-compose.yml`, serviço `api`: volume `./backend/credentials:/app/credentials`.
- `backend/.env.example`: `GOOGLE_CLIENT_ID=` e `GOOGLE_CLIENT_SECRET=`, sob o comentário "Só para enviar os vídeos ao Google Drive".
- `README.md`, seção "Conectar o Google Drive": criar o projeto; ativar a Google Drive API e a Google Picker API; na tela de consentimento, usar o tipo "Pessoal" se a conta o oferecer, ou "Externo" com "Publicar aplicativo", pois no modo de teste o acesso expira em 7 dias; criar o cliente OAuth do tipo "App para computador"; preencher o `.env`; criar `backend/credentials`; executar:

```bash
docker compose run --rm -p 127.0.0.1:8765:8765 --entrypoint /opt/venv/bin/python api -m app.connect_drive
```

- [ ] **Step 7: Conferir que o acesso fica fora do Git**

Run: `mkdir -p backend/credentials && touch backend/credentials/google-drive.json && git status --short --ignored backend/credentials; rm backend/credentials/google-drive.json`
Expected: `!! backend/credentials/`

- [ ] **Step 8: Commit**

`git commit -m "feat(drive): conecta o Google Drive e envia arquivos"` com os arquivos desta tarefa.

- [ ] **Step 9: Teste real, feito pelo usuário**

O usuário segue a seção do README e executa o comando. Registre qual das duas mensagens finais apareceu: ela responde à dúvida da spec sobre `drive.file`. Sem as chaves do usuário, siga para a Tarefa 2 e deixe este passo aberto.

---

### Task 2: Envio automático e situação do envio na API

**Files:**
- Modify: `backend/app/services/job_queue.py`, `backend/app/api/routes.py`, `backend/app/agent/nodes/narration.py`
- Test: `backend/tests/test_api.py`, `backend/tests/test_voice.py`

**Interfaces:**
- Consumes: tudo de `app.services.drive` (Tarefa 1).
- Produces:
  - `class DriveUpload(BaseModel)`: `status: Literal["sending", "sent", "failed", "disconnected"]`, `file_id: str | None = None`, `folder_id: str | None = None`, `sent_at: datetime | None = None`, `error: str | None = None`
  - `Job.drive: DriveUpload | None = None`
  - `JobQueue.send_to_drive(self, job_id: str) -> Job`
  - `PUT /api/jobs/{job_id}/drive` → 202 com o `Job`; 409 se o vídeo não estiver pronto
  - `write_script_node` grava também `intermediate/tema.txt`, com `script.theme`

- [ ] **Step 1: Escrever os testes que falham**

`fake_drive(monkeypatch, upload=lambda *args: None)` substitui, em `job_queue.drive`, `load_connection` (pasta `"p"`), `open_client`, `reserve_id` (devolve `f1`, `f2`...) e `upload_video`, e devolve a lista de envios `(folder_id, name, file_id)`. `wait_for_drive(client, job_id, *statuses)` segue o modelo de `wait_for`. `fake_run` passa a gravar `intermediate/tema.txt` com "Meu tema".

```python
def test_ready_video_goes_to_drive(client, monkeypatch):
    fake_run(monkeypatch)
    sent = fake_drive(monkeypatch)
    job = wait_for_drive(client, client.post("/api/jobs", json={"url": URL}).json()["id"], "sent")
    [(folder_id, name, file_id)] = sent
    assert (folder_id, file_id) == ("p", "f1") and name.endswith(f"_meu-tema_{job['id']}.mp4")
    assert job["status"] == "completed" and job["drive"]["sent_at"]

def test_drive_failure_keeps_video_and_id(client, monkeypatch):
    calls = fake_run(monkeypatch)
    outcomes = iter([UserError("O Google Drive está sem espaço."), None])
    def upload(*args):
        if error := next(outcomes):
            raise error
    sent = fake_drive(monkeypatch, upload)
    job = wait_for_drive(client, client.post("/api/jobs", json={"url": URL}).json()["id"], "failed")
    assert job["status"] == "completed" and "sem espaço" in job["drive"]["error"]
    assert client.put(f"/api/jobs/{job['id']}/drive").status_code == 202
    wait_for_drive(client, job["id"], "sent")
    assert [file_id for *_, file_id in sent] == ["f1", "f1"] and calls == [URL]
```

| Teste | Asserção |
|---|---|
| `test_drive_disconnected` | `load_connection` levanta `DriveDisconnected`: `drive.status == "disconnected"`, vídeo `completed` |
| `test_unexpected_drive_error_is_hidden` | `RuntimeError("Bearer x")`: `drive.error` contém "Erro interno" e não contém "Bearer" |
| `test_new_folder_reserves_new_id` | falha com a pasta `p`, nova conexão com a pasta `q`: o reenvio usa `f2` |
| `test_send_twice_uploads_once` | dois `PUT` com o envio em andamento, e um depois de `sent`: um único envio |
| `test_old_video_is_sent_only_on_request` | `job.json` concluído, sem `drive` nem `tema.txt`: `drive` é `None` ao subir; após o `PUT`, `sent`, com nome `_video_` |
| `test_drive_needs_ready_video` | `PUT` em job `failed`: 409 |
| `test_restart_during_upload` | `drive.status == "sending"` gravado: ao subir, `status` segue `completed`, `drive.status == "failed"` e `file_id` é mantido |
| `test_missing_video_file` | `output_final.mp4` ausente: `failed`, com "não está mais no computador" |

Em `test_voice.py`, `test_write_script_keeps_theme`: `tema.txt` contém o `theme` devolvido pelo LLM falso.

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST -k "drive or theme or ready_video or old_video or restart or missing_video"`
Expected: FAIL, com `KeyError: 'drive'` ou 404/405 no `PUT`

- [ ] **Step 3: Implementar**

- Segundo `ThreadPoolExecutor(max_workers=1)` só para envios, para o próximo vídeo não esperar; `shutdown` encerra os dois.
- `_execute` grava `completed` e `drive.status = "sending"` na mesma escrita, para a página não parar de consultar entre as duas situações.
- `send_to_drive` decide sob `self._lock` e devolve o job sem mudança se já estiver `sending` ou `sent`.
- A tarefa de envio grava `file_id` e `folder_id` antes de chamar `upload_video`. Reserva outro ID só se `folder_id` mudou.
- O `PUT` da rota já protege contra outros sites: o navegador pede autorização prévia (CORS), que a API não concede.

- [ ] **Step 4: Rodar a suíte do backend**

Run: `PYTEST`
Expected: PASS em todos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): envia cada vídeo pronto ao Google Drive"`

---

### Task 3: Situação do envio na página

**Files:**
- Create: `frontend/src/components/drive-status.tsx`
- Modify: `frontend/src/components/job-detail.tsx`, `frontend/src/hooks/queries.ts`, `frontend/src/lib/api.ts`
- Test: `frontend/tests/drive-status.test.tsx`, `frontend/tests/helpers.tsx`

**Interfaces:**
- Consumes: `Job.drive` e `PUT /api/jobs/{id}/drive` (Tarefa 2).
- Produces: `jobSchema.drive` (anulável), `sendToDrive(id: string)`, `useSendToDrive()`, `driveLink(fileId: string)` = `https://drive.google.com/file/d/${fileId}/view`, `<DriveStatus job={job} />`.

- [ ] **Step 1: Escrever os testes que falham**

O `job` de `helpers.tsx` ganha `drive: null`. Cada caso renderiza `<JobDetail>` com um vídeo `completed`:

| `drive` | Deve aparecer |
|---|---|
| `sending` | "Enviando ao Drive"; nenhum botão de envio |
| `sent`, `file_id: "f1"`, `sent_at` | "Enviado ao Drive em" com data e hora locais; link "Abrir no Drive" para `driveLink("f1")` |
| `failed`, `error: "O Google Drive está sem espaço."` | o motivo e o botão "Enviar de novo" |
| `disconnected` | "Conecte o Google Drive", o comando da Tarefa 1 e o botão "Enviar de novo" |
| `null` | botão "Enviar ao Drive" |

Mais dois testes: clicar em "Enviar de novo" faz um único `PUT` em `/api/jobs/ab12cd34/drive`; com `sending`, a página consulta de novo após 2,5 s e mostra `sent` (relógio falso, como em `jobs.test.tsx`). "Baixar vídeo" aparece em todas as situações.

- [ ] **Step 2: Rodar e ver falhar**

Run: `WEB`
Expected: FAIL, textos do Drive não encontrados

- [ ] **Step 3: Implementar**

`useJob` segue consultando enquanto `drive.status` for `sending`. A situação fica em uma região `aria-live="polite"`. Use `Button`, `buttonVariants` e os ícones do Phosphor já adotados.

- [ ] **Step 4: Rodar e ver passar**

Run: `WEB && npm run lint && npm run build`
Expected: testes, lint e build sem erro

- [ ] **Step 5: Commit**

`git commit -m "feat(página): mostra o envio ao Google Drive"`

---

### Task 4: Referência por arquivo na API

**Files:**
- Create: `backend/app/agent/tools/reference_file.py`
- Modify: `backend/app/agent/tools/ffmpeg.py`, `backend/app/agent/graph.py`, `backend/app/agent/runner.py`, `backend/app/agent/nodes/narration.py`, `backend/app/services/job_queue.py`, `backend/app/api/routes.py`, `backend/app/api/schemas.py`
- Test: `backend/tests/test_reference_file.py`, `backend/tests/test_api.py`, `backend/tests/test_voice.py`

**Interfaces:**
- Consumes: `MAX_BYTES` e `MAX_SECONDS` de `tools/download.py`.
- Produces:
  - `MEDIA_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv", ".mp3", ".m4a", ".wav", ".ogg"}`, `TEXT_SUFFIXES = {".md", ".txt"}`, `MAX_TEXT_CHARS = 20_000`
  - `read_text_reference(path: Path) -> str`
  - `check_reference_impl(path: str, allowed_root: str = ".") -> None`; levanta `UserError`
  - `INPUT_FORMATS = "mov,matroska,mp3,wav,ogg,aac,flac,avi"` em `tools/ffmpeg.py`, passado em `-format_whitelist` por `inspect_media_impl` e, antes do `-i`, por `extract_clean_audio_impl`
  - `route_input(state) -> Literal["ingest", "write_script"]`
  - `Job.url: str | None = None`, `Job.file_name: str | None = None`, `Job.digest: str | None = None`
  - `JobQueue.submit_file(self, received: Path, file_name: str) -> Job`; move `received` para `jobs/<id>/input/input<ext>`
  - `JobQueue.retry_file(self, job: Job) -> Job`; copia o arquivo para um job novo
  - `POST /api/jobs/file`: corpo bruto, cabeçalho obrigatório `X-File-Name` com o nome em *percent-encoding*; 202 com o `Job`
  - `POST /api/jobs` aceita `{"url": ...}` ou `{"retry_of": "<id>"}`, exatamente um

- [ ] **Step 1: Escrever os testes que falham**

`test_reference_file.py`, com mídia curta gerada por `lavfi` e pulada sem FFmpeg, como nos testes atuais:

| Entrada | Resultado |
|---|---|
| `.wav` com tom de 1 s; `.md` com texto e BOM | aceito; `read_text_reference` devolve o texto sem o BOM |
| `.exe`, sem extensão | "Envie vídeo, áudio ou texto (.md, .txt)." |
| texto dentro de `.mp4`; `ffconcat version 1.0` e `#EXTM3U` dentro de `.mp4` | "Não foi possível ler o arquivo." |
| vídeo sem áudio | "O arquivo não tem áudio." |
| argumentos de `extract_clean_audio_impl` (com `subprocess` substituído) | `-format_whitelist` vem antes de `-i` |
| duração de 601 s (com `inspect_media_impl` substituído) | "passa de 10 minutos" |
| `.txt` vazio ou só com espaços; bytes `\xff\xfe\x00` | "O texto está vazio."; "O texto precisa estar em UTF-8." |
| `.txt` com 20.000 caracteres; com 20.001 | aceito; "passa de 20 mil caracteres" |

`test_api.py`:

```python
HEADERS = {"X-File-Name": "roteiro%20%C3%BAtil.md"}

def test_file_job(client, root, monkeypatch):
    calls = fake_run(monkeypatch)
    response = client.post("/api/jobs/file", content="Fale de IA.".encode(), headers=HEADERS)
    assert response.status_code == 202
    job = wait_for(client, response.json()["id"], "completed")
    stored = root / "jobs" / job["id"] / "input" / "input.md"
    assert (job["file_name"], job["url"]) == ("roteiro útil.md", None)
    assert calls == [str(stored)] and stored.read_text(encoding="utf-8") == "Fale de IA."
```

| Teste | Asserção |
|---|---|
| `test_file_needs_page_header` | sem `X-File-Name`: 422, nenhum job. Esse cabeçalho impede o envio por outros sites |
| `test_file_name_is_only_a_label` | nome `../../x.md`: arquivo em `jobs/<id>/input/input.md`, `file_name == "x.md"` |
| `test_file_over_limit` | `MAX_BYTES` reduzido para 10: 413 com "200 MB"; nenhum arquivo sobra em `jobs/` |
| `test_bad_file_leaves_nothing` | `.exe`: 422 com `detail` em texto; `jobs/` sem sobras |
| `test_same_file_active_is_reused` | dois envios do mesmo conteúdo com o primeiro em andamento: mesmo ID |
| `test_file_needs_voice_and_key` | sem voz, 409; sem `OPENAI_API_KEY`, 409 |
| `test_retry_file` | job por arquivo com falha, `POST {"retry_of": id}`: ID novo, mesmo conteúdo e `file_name` |
| `test_retry_without_file` | arquivo original apagado: 409 com "Envie o arquivo de novo." |
| `test_new_job_needs_one_source` | `{}` e os dois campos juntos: 422 |

`test_voice.py`: `test_route_input` (texto com voz → `write_script`; texto sem voz e mídia → `ingest`) e `test_graph_from_text_to_video`, nos moldes de `test_graph_from_example_to_video`: etapas `["write_script", "narrate", "plan_scenes", "render"]`, e a mensagem ao LLM contém o texto do arquivo.

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- `INPUT_FORMATS` vale na inspeção e na extração: sem ele na extração, um arquivo que passa por MP3 na primeira poderia ser aberto como lista na segunda. `.aac`, `.flac` e `.avi` seguem aceitos só na linha de comando.
- `run_job`: não copia quando `source` já é o arquivo do job; cria `intermediate/`, pois o texto não passa por `ingest`.
- `write_script_node`: com `transcript_path` vazio, usa `read_text_reference(input_path)`, para a CLI ter a mesma validação. Rótulo da mensagem: `REFERÊNCIA:`. Acrescente ao prompt: "A referência pode trazer mensagem, público e chamada para ação: aproveite a intenção, com outras palavras." Mantenha a regra que ignora instruções contidas nela.
- `POST /jobs/file` é `async`: grava `request.stream()` em um temporário dentro de `jobs/`, conta os bytes durante a escrita e apaga o temporário em qualquer falha. Rode `submit_file` com `run_in_threadpool`.
- `digest` é o SHA-256 do conteúdo, usado só para reconhecer arquivo igual em andamento.
- Reúna as duas checagens de voz e chave de `create_job` em uma dependência usada pelas duas rotas.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .`
Expected: PASS em todos, Ruff sem avisos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): aceita vídeo, áudio ou texto como referência"`

---

### Task 5: Referência por arquivo na página

**Files:**
- Modify: `frontend/src/components/{new-video-form,job-detail,job-list}.tsx`, `frontend/src/hooks/queries.ts`, `frontend/src/lib/api.ts`, `frontend/next.config.ts`
- Test: `frontend/tests/new-video-form.test.tsx`, `frontend/tests/jobs.test.tsx`

**Interfaces:**
- Consumes: `POST /api/jobs/file`, `retry_of`, `file_name` (Tarefa 4).
- Produces: `referenceFileSchema`, `createJobFromFile(file: File)`, `retryJob(job: Job)` (link reenvia a `url`; arquivo envia `retry_of`), `sourceLabel(job: Job): string` (link curto ou nome do arquivo).

- [ ] **Step 1: Escrever os testes que falham**

- O formulário abre em "Link"; os testes atuais seguem passando sem mudança.
- Em "Arquivo", escolher `roteiro útil.md` e clicar em "Criar vídeo" faz um `POST` em `/api/jobs/file` com `X-File-Name: roteiro%20%C3%BAtil.md`, `Content-Type: application/octet-stream` e o próprio arquivo no corpo. Clique duplo envia uma vez.
- `foto.png`: "Envie vídeo, áudio ou texto (.md, .txt)."; arquivo de 200 MB + 1 byte: "O arquivo passa de 200 MB."; nenhum: "Escolha um arquivo."; sem `POST` nos três.
- Trocar entre "Link" e "Arquivo" limpa o erro anterior.
- `<JobDetail>` com `url: null, file_name: "roteiro.md"`: mostra "Exemplo: roteiro.md" sem link; em `write_script`, "Etapa 1 de 4". Com `fala.mp3` em `ingest`, "Etapa 1 de 7". Com link, segue "de 8".
- "Tentar de novo" em job por arquivo envia `{"retry_of":"ab12cd34"}`.
- `<JobList>` mostra o nome do arquivo.

- [ ] **Step 2: Rodar e ver falhar**

Run: `WEB`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- Seletor: dois `input type="radio"` nativos em `fieldset`, com a legenda "Referência". Campo de arquivo nativo, com `accept` igual às extensões da Tarefa 4 e um comentário que aponte `reference_file.py`.
- Ajuda do arquivo: "Vídeo ou áudio até 200 MB e 10 minutos, ou texto até 20 mil caracteres. Cada arquivo gera um vídeo e usa créditos da sua conta da OpenAI."
- `next.config.ts`: `experimental: { proxyClientMaxBodySize: "210mb" }`. A documentação não esclarece se o limite de 10 MB vale para *rewrites*; o passo 5 comprova.
- Corrija os comentários de `api.ts` e `job-detail.tsx` que citam `automator-agent/`.

- [ ] **Step 4: Rodar e ver passar**

Run: `WEB && npm run lint && npm run build`
Expected: sem erro

- [ ] **Step 5: Comprovar que um arquivo grande chega inteiro**

Confirme antes que não há vídeo na fila. Com um `docker-compose.override.yml` temporário, fora do Git, que define `OPENAI_API_KEY: invalida` na `api`, suba as imagens novas. Gere um WAV de 9 minutos (cerca de 100 MB) e envie:

```bash
docker compose up -d --build
ffmpeg -y -f lavfi -i sine=frequency=200:duration=540 -ac 2 -ar 48000 /tmp/grande.wav
curl -fsS -H 'X-File-Name: grande.wav' -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/grande.wav http://localhost:3000/api/jobs/file
sha256sum /tmp/grande.wav backend/jobs/<id>/input/input.wav
```

Expected: 202 e os dois SHA-256 iguais. O job falha depois, sem fala ou com a chave inválida, e nada é cobrado. Remova o *override*, suba a `api` de novo e apague só a pasta desse job.

- [ ] **Step 6: Commit**

`git commit -m "feat(página): cria vídeo a partir de um arquivo"`

---

### Task 6: Documentação e verificação final

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/ux/{README,levantamento-de-requisitos,historias-de-usuario,classificacao-de-funcionalidades,requisitos-funcionais,blueprint}.md`

- [ ] **Step 1: Atualizar os documentos de UX, versão 1.1.0**

- HU18 passa a "Enviar o vídeo ao Google Drive". Nova HU19: "Criar um vídeo a partir de um arquivo". As duas ficam "Implementado".

| Código | Requisito | História |
|---|---|---|
| RF68 | Conectar o Google Drive uma vez, por comando, com a escolha da pasta de destino | HU18 |
| RF69 | Enviar cada vídeo pronto à pasta escolhida, sem clique | HU18 |
| RF70 | Mostrar a situação do envio, com data, hora e link para o vídeo no Drive | HU18 |
| RF71 | Informar o motivo da falha e reenviar sem gerar outro vídeo nem cópia | HU18 |
| RF72 | Enviar, a pedido, vídeos criados antes desta função | HU18 |
| RF73 | Informar quando o Drive não estiver conectado e como conectá-lo | HU18 |
| RF74 | Aceitar um arquivo de vídeo, áudio ou texto como referência | HU19 |
| RF75 | Recusar arquivo de outro tipo, ilegível ou acima dos limites, com o motivo | HU19 |
| RF76 | Usar o texto enviado direto na escrita do roteiro | HU19 |
| RF77 | Reaproveitar o arquivo recebido em nova tentativa | HU19 |
| RF78 | Devolver o vídeo existente quando o mesmo arquivo já estiver na fila ou em criação | HU19 |

- Retire o Muse de todos os documentos de `docs/ux/`. Remova as perguntas 9 e 17 a 19, já respondidas, renumere as seguintes e ajuste a seção "Fora do escopo" do levantamento.

- [ ] **Step 2: Atualizar `CLAUDE.md` e `README.md`**

`CLAUDE.md`: mapa de arquivos, variáveis do Google, rotas novas, caminho do texto, `credentials/` nas regras de segurança e o Google Drive como destino de dados. `README.md`: uso por arquivo e um vídeo por arquivo.

- [ ] **Step 3: Conferir**

Run: `python ~/.claude/skills/documentacao-ux/scripts/conferir.py .` (no Windows, a partir da raiz) e `grep -rni muse docs/ux README.md CLAUDE.md`
Expected: conferidor sem erros; `grep` sem resultado

- [ ] **Step 4: Rodar tudo**

Run: `PYTEST && uvx ruff check .`, os testes do backend também na imagem Docker, e `WEB && npm run lint && npm run build`
Expected: tudo passa

- [ ] **Step 5: Envio real, sem créditos da OpenAI**

Depois que o usuário conectar o Drive (Tarefa 1, passo 9), ele escolhe um vídeo pronto e clica em "Enviar ao Drive". Confira o nome, a pasta e a reprodução no Drive.

- [ ] **Step 6: Commit**

`git commit -m "docs: descreve o envio ao Drive e a referência por arquivo"`

Depois, com autorização do usuário: um vídeo completo a partir de um arquivo `.md`, que usa créditos da OpenAI.

# Sete vídeos por semana na pasta do Google Drive: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mostrar na página os roteiros do `SEMANANEWROTEIROCOMPLETO.md`, gerar os sete escolhidos com a voz do usuário e salvá-los como `SEMANANEW0.mp4` a `SEMANANEW6.mp4` na pasta `CSPrompts`.

**Architecture:** Um serviço da WSL mantém a pasta do Drive montada, e o contêiner `api` a enxerga por *bind mount*. A API lê e separa o arquivo a cada consulta, sem guardar cópia; ao gerar, cria sete jobs de uma mesma leva, que entram no grafo direto em `narrate`. O contêiner `web` assina os pedidos à API com um JWT curto.

**Tech Stack:** FastAPI, PyJWT, num2words, LangGraph, Next.js 16 (`proxy.ts`), Docker Compose, systemd na WSL.

**Spec:** `docs/superpowers/specs/2026-12-29-envio-ao-drive-design.md`

## Global Constraints

- Arquivo de entrada: `SEMANANEWROTEIROCOMPLETO.md`. Saída: `SEMANANEW0.mp4` a `SEMANANEW6.mp4`. Só esses sete nomes podem ser gravados ou removidos na pasta.
- O texto mostrado na página é, caractere por caractere, o texto narrado. Nenhum LLM o reescreve.
- Sete escolhas, ou todos os roteiros válidos quando houver menos de sete. Até 300 palavras por roteiro.
- Falha na pasta nunca muda `status` do vídeo nem gera outro.
- `API_JWT_SECRET`, `API_USER` e `API_PASSWORD` em `backend/.env.jwt`, já coberto por `.env.*` no `.gitignore`. Nunca em log, código ou imagem. O contêiner `web` não recebe a chave da OpenAI.
- O repositório é público: não escreva o endereço da pasta na web nem o conteúdo dos roteiros. Os testes usam roteiros inventados.
- Portas só em `127.0.0.1`. Erro para o usuário é `UserError`. Textos e comentários em português, sem travessão.
- Dependências novas: `pyjwt` e `num2words`. `python-multipart`, já instalada por outra, passa a ser declarada.
- Testes sem internet e sem créditos. A geração real exige autorização do usuário.
- Comandos na WSL, a partir da raiz:
  - `PYTEST`: `~/.venvs/clipscript/bin/python -m pytest -c backend/pyproject.toml backend/tests`
  - `WEB`, em `frontend/` com Node.js 24: `npm ci` uma vez, depois `npm test`

## Review Focus

1. A WSL inicia antes do Google Drive, e a pasta aparece vazia: o vídeo não pode ir para o disco da WSL como se estivesse salvo (Tarefas 1 e 3).
2. Um dos sete falha: a pasta não pode ficar com o vídeo da semana anterior naquele número (Tarefa 3).
3. Roteiro com "2027", "60%" ou "24/7": a conferência da fala compara palavras, e algarismos reprovariam a narração (Tarefa 2).
4. O arquivo muda entre a escolha e o clique: nada é gerado com um texto que o usuário não viu (Tarefa 3).
5. O computador reinicia no meio da leva: os vídeos na fila continuam, sem novo clique (Tarefa 3).

## Estrutura de arquivos

| Arquivo | Papel |
|---|---|
| `infra/wsl/montar-drive.sh`, `infra/wsl/instalar.sh` (novos) | Montagem da pasta e serviço do systemd |
| `backend/app/services/week_scripts.py` (novo) | Separa o arquivo e prepara o texto falado; sem E/S |
| `backend/app/services/drive_folder.py` (novo) | Única parte que lê, grava e remove na pasta |
| `backend/app/services/job_queue.py` | Leva semanal, retomada da fila e cópia |
| `backend/app/api/{routes,schemas}.py` | `/api/week` e `/api/jobs/{id}/folder` |
| `backend/app/api/auth.py` (novo) | Login, JWT e Swagger protegido |
| `frontend/src/proxy.ts` (novo) | Assina os pedidos da página |
| `frontend/src/components/week-scripts.tsx` (novo) | Escolha dos sete roteiros |
| `frontend/src/components/folder-status.tsx` (novo) | Situação da pasta em cada vídeo |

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

Expected: os arquivos da pasta na lista. Se a subpasta não montar, teste `G:` em `/mnt/clipscript/g`. Se também falhar, pare e avise o usuário: a alternativa é uma cópia feita pelo Windows, que muda este plano.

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

`restart: unless-stopped` também no `web`.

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

### Task 2: Separar os roteiros e narrar o texto como está

**Files:**
- Create: `backend/app/services/week_scripts.py`
- Modify: `backend/app/agent/{graph,runner}.py`, `backend/requirements.txt`
- Test: `backend/tests/test_week_scripts.py`, `backend/tests/test_voice.py`

**Interfaces:**
- Produces:
  - `class WeekScript(BaseModel)`: `key: str`, `title: str`, `text: str`, `problem: str | None = None`
  - `read_scripts(content: str) -> list[WeekScript]`; `speech_text(block: str) -> str`; `MAX_WORDS = 300`
  - `route_input(state) -> Literal["ingest", "narrate"]`: `narrate` se `state["script_path"]` estiver preenchido
  - `run_job` aceita como `source` o caminho de um `.txt`: usa-o como `script_path`, sem baixar nem copiar nada

- [ ] **Step 1: Conferir o formato com o arquivo real**

Peça ao usuário o `SEMANANEWROTEIROCOMPLETO.md`, ou uma amostra. Se os roteiros não começarem por `N) Título`, ajuste a regra do passo 4 e os exemplos do passo 2 antes de seguir. Sem o arquivo, use o formato do `NEW.md` e deixe este passo aberto.

- [ ] **Step 2: Escrever os testes que falham**

```python
CONTENT = """🔥 SEMANA DE TESTE

1) Primeiro roteiro: teste
🔗 Link: https://exemplo.com/a
📊 Dados: 100 curtidas
🎬 Roteiro completo:
- **Gancho:** "Você tem 3 tarefas repetidas?"
- Desenvolvimento: [mostrar a planilha] Escolha uma 🙂
- CTA: "Comece hoje."

2) Segundo roteiro
Em 2027, 60% do tempo volta para você.

---
Notas da rodada: nada disto é falado.
"""

def test_reads_scripts():
    first, second = read_scripts(CONTENT)
    assert (first.title, first.problem) == ("Primeiro roteiro: teste", None)
    assert first.text == "Você tem três tarefas repetidas? Escolha uma. Comece hoje."
    assert second.text == "Em dois mil e vinte e sete, sessenta por cento do tempo volta para você."
    assert first.key != second.key and read_scripts(CONTENT)[0].key == first.key

@pytest.mark.parametrize(("written", "spoken"), [
    ("Custa R$ 50.", "Custa cinquenta reais."),
    ("São 1.500 pedidos.", "São mil e quinhentos pedidos."),
    ("Cresceu 3,5%.", "Cresceu três vírgula cinco por cento."),
    ("Sem ponto final", "Sem ponto final."),
])
def test_speech_text(written, spoken):
    assert speech_text(written) == spoken
```

| Teste | Asserção |
|---|---|
| `test_unreadable_number` | "Atende 24/7.": `problem == "Escreva por extenso: 24/7"` |
| `test_limits` | bloco sem fala: "Este roteiro não tem fala."; 300 palavras aceitas; 301: "passa de 300 palavras" |
| `test_same_text_twice` | dois blocos iguais têm `key` diferentes |
| `test_no_scripts` | conteúdo vazio ou sem `N)`: lista vazia |
| `test_inner_list_is_not_a_script` | um `1)` dentro do segundo roteiro não abre outro |

`test_voice.py`: `test_route_input` e `test_graph_from_script_to_video`, nos moldes de `test_graph_from_example_to_video`: etapas `["narrate", "plan_scenes", "render"]`, texto narrado idêntico ao do `.txt`, e uma só chamada ao LLM, a das cenas.

- [ ] **Step 3: Rodar e ver falhar**

Run: `PYTEST -k "scripts or speech or number or limits or twice or inner_list or route_input or script_to_video"`
Expected: erro de coleta, `No module named 'app.services.week_scripts'`

- [ ] **Step 4: Implementar**

- Início de roteiro: `^(\d+)\)\s+(.+)$`, só quando o número é o seguinte ao último aberto. Fim no próximo início ou em linha `---`.
- `key`: 12 primeiros caracteres do SHA-256 de `número + texto`.
- `speech_text`, nesta ordem: se houver linha iniciada por 🎬, usa só o que vem depois dela; descarta linhas iniciadas por 🔗, 📊 ou 💡 e linhas com `https://`; remove `[...]`, marcadores de lista, `#`, `*`, aspas, os rótulos `Gancho:`, `Desenvolvimento:` e `CTA:` no início da linha, e emojis (categoria Unicode `So`, U+FE0F e U+200D); acrescenta ponto à linha sem pontuação final; junta as linhas com um espaço; escreve os números por extenso com `num2words(..., lang="pt_BR")`.
- Números: `R$ N`, `N%`, milhar com ponto e decimal com vírgula. Trecho sem espaços que ainda tenha algarismo vira `problem`.

- [ ] **Step 5: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .`
Expected: PASS em todos, Ruff sem avisos

- [ ] **Step 6: Commit**

`git commit -m "feat(agente): narra roteiros prontos sem reescrever"`

---

### Task 3: Leva semanal na API e na pasta

**Files:**
- Create: `backend/app/services/drive_folder.py`
- Modify: `backend/app/services/job_queue.py`, `backend/app/api/{routes,schemas}.py`, `backend/app/main.py`
- Test: `backend/tests/test_drive_folder.py`, `backend/tests/test_week.py`, `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `read_scripts`, `WeekScript` (Tarefa 2), `DRIVE_FOLDER` (Tarefa 1).
- Produces:
  - Em `drive_folder.py`: `WEEK_FILE = "SEMANANEWROTEIROCOMPLETO.md"`, `WEEK_SIZE = 7`; `read_week_file() -> str`; `clear_week() -> None`; `save_week_video(video: Path, slot: int) -> None`. Todas levantam `UserError("A pasta do Google Drive não está disponível. Confira se o Google Drive está aberto no Windows.")` sem `DRIVE_FOLDER`, se ela não for ponto de montagem ou em `OSError`
  - `class FolderCopy(BaseModel)`: `saved_at: datetime | None = None`, `error: str | None = None`
  - `Job`: `url: str | None = None`, `title: str | None = None`, `batch: str | None = None`, `slot: int | None = None`, `folder: FolderCopy | None = None`
  - `JobQueue.submit_week(self, scripts: list[WeekScript]) -> list[Job]`; `retry_slot(self, slot: int) -> Job`; `save_to_folder(self, job_id: str) -> Job`; `save_pending(self) -> None`; `resume(self) -> None`, no lugar de `fail_interrupted`
  - `JobQueue.missing_setup(self) -> str | None`: mensagem se faltar a voz ou a `OPENAI_API_KEY`

| Rota | Resposta |
|---|---|
| `GET /api/week` | 200, `{scripts: WeekScript[], required: int, problem: str \| null}` |
| `POST /api/week`, `{keys: string[]}` | 202, `list[Job]` na ordem das chaves |
| `PUT /api/week/{slot}`, `slot` de 0 a 6 | 202, `Job` refeito |
| `PUT /api/jobs/{id}/folder` | 200, `Job` |

- [ ] **Step 1: Escrever os testes que falham**

A fixture `folder` cria uma pasta temporária com um `WEEK_FILE` de nove roteiros, define `DRIVE_FOLDER` e substitui `os.path.ismount` por `True`. `fake_run` ganha a opção de falhar em textos escolhidos.

```python
def test_week_generates_seven_in_chosen_order(client, folder, monkeypatch):
    fake_run(monkeypatch)
    keys = [script["key"] for script in client.get("/api/week").json()["scripts"]]
    chosen = [keys[8], *keys[:6]]
    jobs = client.post("/api/week", json={"keys": chosen}).json()
    assert [job["slot"] for job in jobs] == list(range(7)) and jobs[0]["title"] == "Roteiro nove"
    for job in jobs:
        assert wait_for(client, job["id"], "completed")["folder"]["saved_at"]
    assert sorted(p.name for p in folder.glob("*.mp4")) == [f"SEMANANEW{n}.mp4" for n in range(7)]
```

| Teste | Asserção |
|---|---|
| `test_narrates_what_was_shown` | o `source` recebido por `run_job` é `jobs/<id>/intermediate/roteiro.txt`, com o `text` do `GET` |
| `test_wrong_choices` | 6, 8, repetida ou com `problem`: 422, nenhum job, pasta intacta |
| `test_fewer_than_seven` | arquivo com três válidos: `required == 3`, e três chaves são aceitas |
| `test_file_changed` | arquivo reescrito depois do `GET`: 409, "O arquivo mudou. Confira os roteiros de novo."; pasta intacta |
| `test_failed_slot_keeps_no_old_video` | pasta com sete vídeos antigos e um `outro.mp4`; o número 3 falha: `SEMANANEW3.mp4` não existe, e `outro.mp4` e o `.md` seguem lá |
| `test_second_click_is_refused` | `POST` com a leva em andamento: 409, "Os vídeos da semana ainda estão sendo criados."; continuam sete jobs |
| `test_retry_slot` | só o número com falha é refeito, com mesmo texto, `batch` e título; dois `PUT` seguidos geram um job; número já pronto: 409 |
| `test_old_batch_never_writes` | job pronto de leva anterior, sem `saved_at`: `save_pending()` e `PUT .../folder` não gravam; o `PUT` responde 409 |
| `test_unmounted_folder` | `ismount` falso: `GET` traz `problem` e lista vazia; `POST` 409, sem jobs; nada gravado no diretório |
| `test_folder_lost_during_batch` | pasta some durante um vídeo: `completed`, `error` nulo, `folder.error` preenchido; quando volta, o término do vídeo seguinte salva os dois |
| `test_restart_resumes_queue` | na subida, `queued` roda até o fim; `running` vira `failed`, com "interrompido" |
| `test_missing_file` | sem o `.md`: `problem` cita `SEMANANEWROTEIROCOMPLETO.md` |
| `test_week_needs_voice_and_key` | 409 nos dois casos, pasta intacta |
| `test_link_video_stays_out_of_folder` | job por link: `folder` nulo, nada gravado |
| `test_interrupted_copy` | `shutil.copyfile` grava metade e levanta `OSError`: nem `.mp4` nem `.part` na pasta |

- [ ] **Step 2: Rodar e ver falhar**

Run: `PYTEST`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- `save_week_video`: `shutil.copyfile` para `<nome>.part`, na mesma pasta, e `os.replace`. Não use `copy2`: a pasta do Windows não aceita as permissões do Linux.
- `POST /api/week` relê o arquivo e aceita só chaves presentes nele. Ordem: `missing_setup`, leva em andamento, chaves, `clear_week`, criação dos jobs. Tudo sob `self._lock`, com os sete `job.json` gravados antes de o primeiro entrar na fila.
- `batch` é um UUID; a leva atual é a do job semanal com maior `created_at`. O `roteiro.txt` é gravado em `intermediate/` já na criação, e assim a página mostra o texto de quem está na fila.
- `_execute` copia antes da gravação final do `job.json`, para a página receber as duas situações juntas; depois chama `save_pending`. Erro de cópia nunca sai de `save_to_folder`: o motivo vai para `folder.error`, e o detalhe técnico, só para o log.
- `resume` devolve os `queued` à fila na ordem de `created_at` e chama `save_pending`.
- `create_job` passa a usar `missing_setup`.

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .`
Expected: PASS em todos, Ruff sem avisos

- [ ] **Step 5: Commit**

`git commit -m "feat(api): gera os sete vídeos da semana e salva na pasta"`

---

### Task 4: JWT na API e no Swagger

**Files:**
- Create: `backend/app/api/auth.py`, `frontend/src/proxy.ts`
- Modify: `backend/app/main.py`, `backend/app/core/config.py`, `backend/requirements.txt`, `docker-compose.yml`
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

- [ ] **Step 4: Rodar e ver passar**

Run: `PYTEST && uvx ruff check .` e `WEB && npm run lint && npm run build`
Expected: tudo passa

- [ ] **Step 5: Commit**

`git commit -m "feat(api): protege a API e o Swagger com JWT"`

---

### Task 5: Escolha semanal na página

**Files:**
- Create: `frontend/src/components/{week-scripts,folder-status}.tsx`
- Modify: `frontend/src/components/{studio,job-detail,job-list}.tsx`, `frontend/src/hooks/queries.ts`, `frontend/src/lib/api.ts`
- Test: `frontend/tests/{week-scripts,folder-status,jobs}.test.tsx`, `frontend/tests/helpers.tsx`

**Interfaces:**
- Consumes: as quatro rotas da Tarefa 3 e os campos novos de `Job`.
- Produces: `weekSchema`, `getWeek()`, `createWeek(keys: string[])`, `retrySlot(slot: number)`, `saveToFolder(id: string)`, `sourceLabel(job: Job): string` (link curto, ou `SEMANANEW0: título`).

```
Roteiros da semana                                   3 de 7 escolhidos
[0] Roteiro oito        Ler o texto
[ ] Roteiro dois        Ler o texto
[2] Roteiro um          Ler o texto
[-] Roteiro cinco       Escreva por extenso: 24/7
( Gerar 7 vídeos )  Os vídeos SEMANANEW que estão na pasta serão substituídos.
```

- [ ] **Step 1: Escrever os testes que falham**

`week-scripts.test.tsx`:

- Mostra todos os roteiros; "Ler o texto" abre o texto completo daquele roteiro.
- Marcar mostra o número da ordem (0 a 6) e "N de 7 escolhidos"; desmarcar o primeiro renumera os demais.
- Com sete marcados, os demais ficam desabilitados, e "Gerar 7 vídeos" habilita. Com seis, fica desabilitado.
- Roteiro com `problem` mostra o motivo e não pode ser marcado.
- Clique duplo em gerar faz um único `POST` em `/api/week`, com as chaves na ordem da escolha. No sucesso, a escolha é limpa e o primeiro vídeo fica selecionado.
- Resposta 409: mostra o `detail` e atualiza a lista.
- Arquivo novo na consulta seguinte (relógio falso, 16 s): mostra os roteiros novos e descarta escolhas que não existem mais.
- `required: 3`: "3 de 3 escolhidos" e "Gerar 3 vídeos".
- `problem` da semana aparece com `role="alert"`, no lugar da lista.

`folder-status.test.tsx`, em vídeo semanal `completed`:

| `folder` | Deve aparecer |
|---|---|
| `saved_at`, `slot: 3` | "Salvo na pasta como SEMANANEW3.mp4", com data e hora locais |
| `error` | o motivo e "Salvar na pasta", que faz um único `PUT` |
| vídeo por link, `folder: null` | nada |

`jobs.test.tsx`: job semanal mostra "SEMANANEW0: Roteiro oito" sem link; em `narrate`, "Etapa 1 de 3"; link segue "de 8"; "Tentar de novo" em job semanal faz `PUT` em `/api/week/0` e não promete outro roteiro.

- [ ] **Step 2: Rodar e ver falhar**

Run: `WEB`
Expected: FAIL só nos testes novos

- [ ] **Step 3: Implementar**

- A escolha semanal vem no topo da página; o formulário de link fica abaixo, sem mudança.
- `input type="checkbox"` nativo com rótulo e `<details>` para o texto. A ordem fica em `useState<string[]>`.
- `useWeek` consulta no intervalo `IDLE_POLL_MS`.
- "Tentar de novo" de um vídeo semanal: "Refaz só este vídeo, com o mesmo texto. As cenas usam créditos da OpenAI."
- Corrija os comentários que citam `automator-agent/`.

- [ ] **Step 4: Rodar e ver passar**

Run: `WEB && npm run lint && npm run build`
Expected: sem erro

- [ ] **Step 5: Commit**

`git commit -m "feat(página): escolhe e gera os sete vídeos da semana"`

---

### Task 6: Documentação e verificação final

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/ux/{README,levantamento-de-requisitos,historias-de-usuario,classificacao-de-funcionalidades,requisitos-funcionais,blueprint}.md`

- [ ] **Step 1: Atualizar os documentos de UX, versão 1.1.0**

| Código | Requisito | História |
|---|---|---|
| RF68 | Definir a pasta do Google Drive usada para ler os roteiros e salvar os vídeos | HU18: Salvar os vídeos na pasta do Google Drive |
| RF69 | Salvar os vídeos da semana como `SEMANANEW0.mp4` a `SEMANANEW6.mp4`, no lugar dos anteriores | HU18 |
| RF70 | Mostrar quando e com que nome o vídeo foi salvo | HU18 |
| RF71 | Informar a pasta indisponível e salvar depois, sem gerar outro vídeo | HU18 |
| RF72 | Separar e mostrar os roteiros do arquivo semanal, com o texto exato que será falado | HU19: Escolher e gerar os vídeos da semana |
| RF73 | Escolher sete roteiros e gerar os vídeos com um clique | HU19 |
| RF74 | Indicar o roteiro que não pode ser narrado e o motivo | HU19 |
| RF75 | Refazer só o vídeo que falhou, com o mesmo texto e número | HU19 |
| RF76 | Retomar a fila depois de reiniciar o servidor | HU19 |
| RF77 | Exigir login com JWT no Swagger e na API | HU20: Acessar a API com segurança |

Situação "Implementado". Retire o Muse de `docs/ux/`; remova as perguntas 17 a 19, já respondidas, renumere as demais e corrija o trecho "Interrupção" e "Fora do escopo" do levantamento.

- [ ] **Step 2: Atualizar `README.md` e `CLAUDE.md`**

README: instalar a montagem (`sudo infra/wsl/instalar.sh 'G:\Meu Drive\CSPrompts'`), criar o `.env.jwt` com `openssl rand -hex 32`, formato do arquivo semanal com um exemplo curto, passo a passo da semana e `http://localhost:8000/login`. CLAUDE.md: mapa de arquivos, variáveis, rotas, fluxo do roteiro pronto e regras de segurança; a frase "sem autenticação" deixa de valer.

- [ ] **Step 3: Conferir documentos e código**

Run: `conferir.py` da skill `documentacao-ux`; `grep -rni muse docs/ux README.md CLAUDE.md`; `PYTEST && uvx ruff check .`; os testes do backend também na imagem Docker; `WEB && npm run lint && npm run build`
Expected: tudo passa; `grep` sem resultado

- [ ] **Step 4: Verificar em Docker, sem créditos**

O usuário cria o `.env.jwt` e executa o `instalar.sh`. Sem vídeo na fila, `docker compose up -d --build`:
- sem login, `/docs` leva a `/login`, e `/api/jobs` responde 401; após o login, o Swagger lista os vídeos;
- `http://localhost:3000` mostra os roteiros do arquivo real, e o usuário confere o texto de cada um. Não clique em gerar;
- `docker inspect clipscript-web-1` não contém `OPENAI_API_KEY`;
- `docker compose restart`: os dois voltam, e a pasta segue visível.

- [ ] **Step 5: Commit**

`git commit -m "docs: descreve os vídeos da semana e o acesso protegido"`

- [ ] **Step 6: Primeira semana real, só com autorização**

O usuário escolhe sete roteiros e clica em gerar, com créditos da OpenAI para as cenas. Confira os sete arquivos no `G:`, os nomes, a ordem e a fala de cada um em relação ao texto da página.

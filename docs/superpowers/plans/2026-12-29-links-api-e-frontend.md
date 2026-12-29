# Links, API e frontend: plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development ou superpowers:executing-plans para executar este plano tarefa a tarefa. Os passos usam caixas (`- [ ]`) para acompanhamento.

**Objetivo:** colar o link de um vídeo em uma página, acompanhar o andamento e baixar um vídeo novo sobre o mesmo tema, narrado com a voz do usuário.

**Arquitetura:** a API FastAPI recebe o link, cria um job em `jobs/{id}/` e o executa em segundo plano, um por vez, com o grafo atual no modo `--narrar`. Um adaptador novo baixa com yt-dlp só o áudio do exemplo. O frontend Next.js fala apenas com a própria origem e repassa `/api/*` à API por *rewrite*.

**Stack:** FastAPI 0.170, Uvicorn 0.58, yt-dlp 2026.12.12 (com `yt-dlp-ejs` e o Node.js da imagem); Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn/ui, React Hook Form 7, Zod 4, TanStack Query 5, Zustand 5, Three.js 0.188, Phosphor 2; Vitest e Testing Library.

**Spec:** não há documento separado. A spec é o pedido de 29/12/2026: o pipeline não pode depender de vídeo local, "eu sempre fornecerei links"; endpoints em FastAPI; frontend "simples, mas funcional" com a stack acima. "tree.js" foi entendido como Three.js.

## Decisões

| Tema | Decisão |
|---|---|
| Uso do link | Só o áudio é baixado, para extrair o tema. Nenhuma imagem ou som do exemplo entra no vídeo final |
| Links aceitos | YouTube, Instagram e TikTok, `https`, vídeos públicos de até 10 minutos. Lista fixa: impede que a API acesse a rede interna |
| Conteúdo bloqueado | Vídeo privado, com login ou recusado pela plataforma gera erro claro. Sem cookies da conta e sem contornar verificação de robô |
| Fila | Um `ThreadPoolExecutor(max_workers=1)`: a WSL tem 4,9 GB e cada job usa cerca de 3 GB |
| Estado | `jobs/{id}/job.json`. Sem banco. Job interrompido por reinício vira `failed` |
| Acesso | Só nesta máquina (`127.0.0.1`), sem login. Publicar na internet exige autenticação e é outro plano |
| TanStack Query | Dados da API, com consulta a cada 2 s enquanto houver job ativo |
| Zustand | Só o job selecionado na tela, guardado no navegador |
| Three.js | Mostra a partitura da voz em 3D: uma barra por palavra, altura pela nota, largura pela duração, brilho pela intensidade |
| Linha de comando | Continua. `--narrar` passa a aceitar link ou arquivo |

## Restrições globais

- Regras do `CLAUDE.md`: lógica externa em `scripts/*_tools.py`, `*_impl`, `validate_safe_path`, nós sem E/S externa direta.
- Cada job faz duas chamadas pagas à OpenAI. Testes nunca chamam OpenAI, plataformas de vídeo nem o modelo de voz.
- `OPENAI_API_KEY` e `HF_TOKEN` ficam só no contêiner da API. O frontend não recebe segredo algum.
- Textos da interface em português do Brasil, sem travessão, "IA" e não "AI".
- Interface utilizável por teclado, com contraste AA, de 360 px a desktop, e sem animação com `prefers-reduced-motion`.
- Mudanças sem commit até o usuário ver a diff; nenhum envio ao GitHub sem pedido.

## Foco de revisão

1. Link válido de vídeo privado, removido ou bloqueado: o job falha com mensagem compreensível, sem chamar a OpenAI (Tarefa 1).
2. Link de playlist, transmissão ao vivo ou vídeo longo: baixa só o vídeo indicado; recusa ao vivo e acima de 10 minutos (Tarefa 1).
3. Duplo clique ou reenvio do mesmo link enquanto ele roda: devolve o job existente, sem gastar de novo (Tarefa 2).
4. API reiniciada no meio de um job: aparece como falho, e a fila continua a funcionar (Tarefa 2).
5. API fora do ar: a página avisa e se recupera sozinha, sem ficar em branco (Tarefa 3).

## Arquivos

| Arquivo | Mudança |
|---|---|
| `automator-agent/scripts/download_tools.py` | Novo: valida o link e baixa o áudio |
| `automator-agent/agent_graph.py` | Extrai `run_job`, usado pela linha de comando e pela API |
| `automator-agent/api.py` | Novo: endpoints, fila e `job.json` |
| `automator-agent/tests/test_download.py`, `tests/test_api.py` | Novos |
| `automator-agent/requirements.txt`, `Dockerfile` | FastAPI, Uvicorn, yt-dlp; porta 8000 |
| `web/` | Novo: aplicação Next.js e seu `Dockerfile` |
| `docker-compose.yml` | Novo: `api` e `web`, portas só em `127.0.0.1` |
| `.gitignore`, `CLAUDE.md`, `README.md` | `.next/`, novo fluxo e comandos |

---

### Tarefa 0: Fechar a etapa da voz

O código de perfil e narração está escrito e ainda não foi testado. A API depende dele.

- [ ] **Passo 1:** suíte completa no contêiner novo. Esperado: tudo passa; Ruff com no máximo 29 avisos.
- [ ] **Passo 2:** `--criar-voz` com o trecho de 18 a 31 s aprovado pelo usuário. Esperado: `timbre.safetensors` e `partitura.json` em `voices/default/`.
- [ ] **Passo 3:** narrar um roteiro de 70 a 75 palavras com o perfil, sem OpenAI, com `--memory=3500m`. Esperado: aceito em até 3 tomadas. Se não for, ajustar antes da Tarefa 1.

### Tarefa 1: Links no pipeline

**Interfaces produzidas**
- `ALLOWED_HOSTS: dict[str, str]`: host para extrator, com `youtube.com`, `www.youtube.com`, `m.youtube.com`, `youtu.be`, `instagram.com`, `www.instagram.com`, `tiktok.com`, `www.tiktok.com`, `vm.tiktok.com`.
- `validate_video_url(url: str) -> str`: devolve a URL ou gera `ValueError`.
- `download_audio_impl(url: str, output_dir: str, allowed_root: str = ".") -> str`: caminho de `input.<ext>`. Falha da plataforma vira `RuntimeError` com "Não foi possível baixar o vídeo".
- `run_job(root: Path, job_id: str, source: str, voice_dir: Path | None, on_step: Callable[[str], None] = lambda step: None) -> str`: em `agent_graph.py`; baixa ou copia a entrada, executa o grafo e devolve o caminho do vídeo. `on_step` recebe o nome da etapa ao começar: `download` e depois os nomes dos nós. Status `failed` do grafo vira `RuntimeError`.

- [ ] **Passo 1: escrever os testes que falham**, com `yt_dlp.YoutubeDL` falso:

```python
@pytest.mark.parametrize("url", [
    "http://youtube.com/watch?v=a", "https://youtube.com.evil.com/a", "https://127.0.0.1/a",
    "https://user@youtube.com/a", "https://youtube.com:8443/a", "file:///etc/passwd", "",
])
def test_rejects_url(url):
    with pytest.raises(ValueError):
        validate_video_url(url)

def test_download_options(...):
    # opções entregues ao yt-dlp
    assert opts["format"] == "bestaudio/best" and opts["noplaylist"] is True
    assert opts["max_filesize"] == 200 * 1024 * 1024 and "node" in opts["js_runtimes"]
    assert all("generic" not in e for e in opts["allowed_extractors"])

def test_match_filter():
    assert "10 minutos" in reject({"duration": 601}) and "ao vivo" in reject({"is_live": True})
    assert reject({"duration": 600}) is None
```

  Mais: `test_private_video_message` (`DownloadError` vira `RuntimeError`, sem chamar o LLM) e `test_run_job_reports_steps` (grafo real com simulações: `["download", "ingest", "preprocess_audio", "transcribe", "write_script", "narrate", "plan_scenes", "render"]`).
- [ ] **Passo 2:** rodar e confirmar a falha.
- [ ] **Passo 3: implementar.** `main` passa a usar `run_job`; com `--narrar`, `input` que começa com `https://` é link. Usar `app.stream(..., stream_mode="tasks")` para saber quando cada nó começa.
- [ ] **Passo 4:** rodar a suíte. Depois, baixar um link real indicado pelo usuário, sem LLM, e conferir que há áudio.

### Tarefa 2: API

**Interfaces**
- Consome: `validate_video_url`, `run_job`.
- Produz `Job = {id, url, status: "queued"|"running"|"completed"|"failed", step: str | null, error: str | null, created_at: ISO 8601}` e:

| Endpoint | Resposta |
|---|---|
| `GET /api/voice` | `{ready: bool, notes: [{word, start, end, note, midi, loudness_db}]}` |
| `POST /api/jobs` com `{url}` | 202 e `Job`; 409 sem perfil de voz; 422 com link inválido |
| `GET /api/jobs` | `Job[]`, do mais novo ao mais antigo |
| `GET /api/jobs/{id}` | `Job` com `script: str \| null`; 404 se não existir |
| `GET /api/jobs/{id}/video` | MP4 com suporte a `Range`; 404 se não estiver pronto. `?download=1` baixa como `clipscript-{id}.mp4` |

- [ ] **Passo 1: escrever os testes que falham** (`TestClient`, `run_job` simulado):
  - `test_job_lifecycle`: 202, depois `completed`, roteiro no detalhe e vídeo servido com status 206 para `Range: bytes=0-9`.
  - `test_failed_job_shows_error`: a mensagem da exceção aparece em `error`, sem *traceback* nem caminho do servidor.
  - `test_same_url_returns_active_job`: dois `POST` do mesmo link com o primeiro ativo devolvem o mesmo `id` e uma só execução.
  - `test_jobs_run_one_at_a_time`: dois links diferentes nunca se sobrepõem.
  - `test_restart_marks_interrupted`: `job.json` em `running` vira `failed` com "interrompido" ao subir a API.
  - `test_rejects_bad_id`: `id` fora de `^[0-9a-f]{8}$` gera 422, inclusive `..%2f`.
  - `test_rejects_foreign_host`: cabeçalho `Host: evil.com` gera 400 (`TrustedHostMiddleware`: `localhost`, `127.0.0.1`, `api`).
- [ ] **Passo 2:** rodar e confirmar a falha.
- [ ] **Passo 3: implementar.** Gravar `job.json` em arquivo temporário e trocar com `os.replace`. Endpoints `def`, não `async`. Pastas de `jobs/` sem `job.json`, criadas pela linha de comando, são ignoradas. Sem CORS.
- [ ] **Passo 4:** rodar a suíte.

### Tarefa 3: Frontend

**Arquivos em `web/`:** `app/page.tsx`, `app/layout.tsx`, `components/{new-video-form,job-list,job-detail,voice-score}.tsx`, `lib/{api,store}.ts`, `next.config.ts`, `Dockerfile` e os componentes do shadcn.

**Interfaces**
- `lib/api.ts`: schemas Zod `jobSchema`, `jobDetailSchema`, `voiceSchema` e `newJobSchema` (mesmos hosts da Tarefa 1); `getVoice()`, `listJobs()`, `getJob(id)`, `createJob(url)`; toda resposta passa pelo schema.
- `lib/store.ts`: `useSelection: {jobId: string | null, select(id)}`.
- `next.config.ts`: *rewrite* de `/api/:path*` para `API_URL` (padrão `http://127.0.0.1:8000`).

**Tela única**
1. Topo com o nome e a partitura da voz em 3D. Ao lado, o texto alternativo: quantidade de palavras e nota mediana.
2. Campo "Link do vídeo de exemplo" e botão "Criar vídeo". Abaixo: "Cada vídeo usa créditos da sua conta da OpenAI."
3. Lista de vídeos com situação e ícone do Phosphor.
4. Detalhe: etapa atual em linguagem simples, por exemplo "Narrando com a sua voz"; ao concluir, player vertical, roteiro e botão "Baixar vídeo"; em falha, a mensagem e "Tentar de novo".

- [ ] **Passo 1:** criar o projeto com `create-next-app` e `shadcn init`, sem telemetria. Antes do visual, usar a skill `frontend-design`.
- [ ] **Passo 2: escrever os testes que falham** (Vitest):
  - `new-video-form`: link inválido mostra "Use um link do YouTube, Instagram ou TikTok" e não chama a API; envio válido chama `createJob` uma vez, com o botão desativado durante o envio; sem perfil de voz, o formulário explica como criá-lo.
  - `job-detail`: mostra a etapa em português; `completed` mostra player e download; `failed` mostra a mensagem.
  - `job-list`: com a API fora do ar, mostra "Sem conexão com o servidor. Tentando de novo..." e volta ao normal na resposta seguinte.
- [ ] **Passo 3:** rodar e confirmar a falha.
- [ ] **Passo 4: implementar.** `voice-score` usa Three.js puro, carregado só no navegador com `next/dynamic`; libera geometria, material e renderizador ao desmontar; desenha um único quadro com `prefers-reduced-motion`; sem WebGL, fica só o texto.
- [ ] **Passo 5:** testes, `tsc --noEmit`, ESLint e `next build` sem erros.

### Tarefa 4: Subir tudo e testar com um link real

- [ ] **Passo 1:** `docker-compose.yml` com `api` (`mem_limit: 3500m`, `shm_size: 1g`, `.env`, `jobs/`, `voices/`, volume `clipscript-models`) e `web` (saída `standalone`, `API_URL=http://api:8000`), publicados em `127.0.0.1:8000` e `127.0.0.1:3000`.
- [ ] **Passo 2:** no Chrome, conferir formulário, erro de link, API parada e religada, 360 px e desktop, teclado e console sem erros.
- [ ] **Passo 3:** com o link e a autorização do usuário para duas chamadas à OpenAI, criar um vídeo pela página. Conferir 10 quadros, duração, roteiro e semelhança de frases com o exemplo.
- [ ] **Passo 4:** atualizar `README.md` e `CLAUDE.md`; mostrar a diff.

## Fora do escopo

Login e publicação na internet, criação do perfil de voz pela página (continua por `--criar-voz`), cancelar ou apagar jobs, vídeo original com gráficos por cima via página, outras plataformas e notificações em tempo real.

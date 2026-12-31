# ClipScript: instruções para assistentes de código

Pipeline local em Python que recebe um vídeo ou áudio falado, transcreve e renderiza um MP4. Com vídeo, um LLM gera storyboard e composição HyperFrames (HTML/CSS/GSAP), que são validados. Só com áudio, o LLM escolhe títulos e ícones e o Python desenha o vídeo. Com `--narrar`, a entrada é só um exemplo: o LLM escreve um roteiro original, a voz clonada do usuário o narra e o código desenha e anima cada cena, com efeitos sonoros e música do Coverr. Uma API FastAPI e uma página Next.js fazem isso a partir de um link ou de sete roteiros prontos por semana, lidos de uma pasta do Google Drive, onde os vídeos são salvos. Com `PRODUCAO_AUTOMATICA=1`, a leva semanal começa sozinha quando o arquivo chega. Uso local, um job por vez, sem banco ou CI.

## Stack

| Item | Tecnologia |
|---|---|
| Linguagem | Python (3.11 no contêiner, 3.12 local) |
| Orquestração | LangGraph (`StateGraph`), langchain-core (`@tool`) |
| LLM | langchain-openai (`ChatOpenAI`), saída estruturada com Pydantic v2 |
| Transcrição | faster-whisper, timestamps por palavra |
| Voz clonada | Pocket TTS 4.0.1 em CPU (`tokenizers<0.23`); partitura da fala só com NumPy |
| Links | yt-dlp, só o áudio, com o Node.js da imagem como runtime de JS |
| API | FastAPI e Uvicorn, um único processo; PyJWT (HS256) |
| Texto falado | num2words, números por extenso em pt_BR |
| Frontend | Next.js 16, TypeScript, Tailwind 4, shadcn/ui (Base UI), React Hook Form, Zod, TanStack Query, Zustand, Three.js, Phosphor |
| Mídia | binários `ffmpeg` e `ffprobe` no PATH |
| Composição e render | CLI `hyperframes` 0.10.80 via `npx` (versão fixa em `HYPERFRAMES_PACKAGE`), Node.js >= 22.19 |
| Render só de áudio | Pillow para os quadros, FFmpeg por stdin; fontes Inter e Font Awesome 4.7 |
| Vídeos narrados | SVG e movimentos em Python, animados por GSAP 3.14.2 no HyperFrames; voz e efeitos com NumPy e SciPy; música da API do Coverr por `httpx` |
| Persistência | arquivos em `jobs/{job_id}/`, sem banco |

Variáveis de ambiente (`.env`, lido por `load_dotenv`): `OPENAI_API_KEY` (obrigatória), `LLM_MODEL` (`gpt-6.1-terra`; o `gpt-4o` não passou na revisão visual), `WHISPER_MODEL` (`medium`), `WHISPER_DEVICE` (`auto`), `WHISPER_COMPUTE_TYPE` (`float16` em `cuda`, senão `int8`), `COVERR_API_KEY` (opcional, só para a música; sem ela o vídeo sai sem música), `PRODUCAO_AUTOMATICA` (`1` liga a leva semanal automática; padrão desligado), `HF_TOKEN` (só para `--criar-voz`; exige aceitar os termos de `kyutai/pocket-tts`). Em `backend/.env.jwt`, lido por `api` e `web`: `API_JWT_SECRET` (32 caracteres ou mais), `API_USER` e `API_PASSWORD` (12 ou mais); a API não sobe sem eles. `DRIVE_FOLDER` é fixada em `docker-compose.yml`.

## Mapa de arquivos

| Caminho | Papel |
|---|---|
| `backend/app/main.py`, `backend/app/cli.py` | Pontos de entrada: `create_app` (API) e linha de comando |
| `backend/app/api/` | `routes.py` (endpoints), `schemas.py` (contratos HTTP) e `auth.py` (login, JWT e Swagger protegido) |
| `backend/app/services/job_queue.py` | Fila de um job por vez, `job.json`, leva semanal, uma nova tentativa automática, retomada e cópia para a pasta |
| `backend/app/services/auto_week.py` | Vigia do arquivo semanal e registro da última leva em `jobs/semana.json` |
| `backend/app/services/week_scripts.py` | Separa o arquivo semanal e prepara o texto falado; sem E/S |
| `backend/app/services/drive_folder.py` | Única parte que lê, grava e remove na pasta do Google Drive |
| `infra/wsl/` | `montar-drive.sh` e `instalar.sh`: serviço e timer do systemd que montam a pasta em `/mnt/clipscript/drive` |
| `backend/app/core/config.py` | `ROOT` e leitura do `.env` |
| `backend/app/agent/graph.py` | Roteamento e montagem do grafo |
| `backend/app/agent/state.py`, `schemas.py`, `llm.py` | `PipelineState`, saídas estruturadas do LLM e `get_llm` |
| `backend/app/agent/nodes/` | Nós: `audio.py` (entrada e transcrição), `narration.py` (roteiro e voz), `sound.py` (emoção da voz e clima da música), `animation.py` (divisão da fala, escolha e montagem das cenas), `overlay.py` (gráficos sobre vídeo), `rendering.py` (cenas, render e falha) |
| `backend/app/agent/runner.py` | `run_job`: estado inicial e execução de um job |
| `backend/app/agent/tools/download.py` | Valida o link (`ALLOWED_HOSTS`) e baixa o áudio do exemplo |
| `backend/app/core/errors.py` | `UserError`: a única exceção cuja mensagem aparece na página |
| `backend/app/agent/tools/ffmpeg.py` | Adaptador FFmpeg/FFprobe: inspeção, WAV 16 kHz mono, tratamento (`VOICE_FILTER`) e inclusão da voz, ducking. Define `validate_safe_path`, usado por todos os adaptadores |
| `backend/app/agent/tools/whisper.py` | Adaptador faster-whisper; grava `transcript.json`; modelo em cache por `lru_cache` |
| `backend/app/agent/tools/score.py` | Partitura da fala: nota, duração e intensidade de cada palavra |
| `backend/app/agent/tools/voice.py` | Perfil de voz e narração com Pocket TTS |
| `backend/app/agent/tools/pacing.py` | Limpa a narração, iguala o volume das palavras e ajusta as pausas à pontuação |
| `backend/app/agent/tools/emotion.py` | Curva de tom e volume por frase (`CURVES`) e acabamento da voz; se o ajuste tremer, vale a voz sem ele |
| `backend/app/agent/tools/music.py` | Catálogo e faixas do Coverr em `jobs/trilhas/`; guarda só as sete últimas |
| `backend/app/agent/tools/effects.py` | Efeitos sonoros gerados a partir dos movimentos (`SOUNDS`) e mixagem final |
| `backend/app/agent/drawings/` | `pieces.py` (peças SVG), `layouts.py` (os 12 desenhos, `LAYOUTS`, e o vocabulário da IA), `composition.py` (cenas, transições e legenda), `motion.js` (executa os movimentos; não muda entre vídeos) e `sheet.py` (folha com todos os desenhos) |
| `backend/app/agent/tools/hyperframes.py` | Adaptador do CLI: `lint`, `check`, `snapshot`, `render` |
| `backend/app/agent/tools/scene_renderer.py` | Vídeo de entrada só de áudio: tempo das cenas e legendas, layout, desenho dos quadros e envio ao FFmpeg. `ICONS` é o vocabulário de ícones do LLM |
| `backend/config/DESIGN.md` | Guia visual das entradas com vídeo, enviado inteiro ao LLM; valores iniciais neutros |
| `backend/tests/test_pipeline.py` | Testes unitários e de integração com FFmpeg |
| `backend/tests/test_runner.py` | Queda de conexão com a OpenAI e devolução de memória |
| `backend/tests/test_python_render.py` | Testes do render em Python; exigem as fontes do contêiner |
| `backend/tests/test_voice.py` | Testes de partitura, voz e narração; exigem as dependências do contêiner |
| `backend/tests/test_week_scripts.py`, `test_week.py`, `test_auth.py` | Testes do arquivo semanal, da leva com a pasta e do acesso; `helpers.py` e `conftest.py` são comuns |
| `backend/tests/test_drawings.py`, `test_animation.py`, `test_emotion.py`, `test_pacing.py`, `test_music.py`, `test_effects.py`, `test_auto_week.py`, `test_cli_teste.py` | Testes dos desenhos, da montagem, da voz, do som e da produção automática, sem internet |
| `backend/voices/default/` | Perfil da voz do usuário: `timbre.safetensors`, `partitura.json` e a gravação. Dado biométrico, fora do Git e da imagem |
| `backend/jobs/` | Artefatos por execução, inclusive `scenes/`, a composição gerada pelo LLM e sobrescrita a cada tentativa |
| `frontend/src/` | Página: `proxy.ts` (assina com JWT os pedidos à API), `app/` (rotas), `components/`, `hooks/queries.ts` (TanStack Query), `stores/selection.ts` (job selecionado), `lib/api.ts` (contratos Zod e chamadas). Testes em `frontend/tests/` |
| `docker-compose.yml` | Sobe `api` e `web`, com portas só em `127.0.0.1` |
| `.github/workflows/ci.yml` | Lint, testes e imagens Docker a cada pull request e na `main` |
| `backend/Dockerfile` | Imagem com Python, Node.js, FFmpeg e Chromium, sem root |
| `backend/requirements.txt` | Dependências com versão mínima, sem lockfile |

`ROOT` é a pasta `backend/` (`/app` no contêiner). `run_job` baixa ou copia a entrada para o job e usa `assets/audio/music.mp3` só se existir.

## Fluxo de dados

```
input.mp4
  -> ingest            ffprobe -> metadata; vídeo copiado para scenes/source.*
  -> preprocess_audio  intermediate/audio_clean.wav
  -> transcribe        intermediate/transcript.json
  -> storyboard        LLM -> Storyboard -> intermediate/storyboard.json
  -> generate_code     LLM -> HyperFramesCodeBundle -> scenes/{index.html,styles.css,main.js}
  -> validate          tag do vídeo original + lint + check + snapshot, depois LLM multimodal -> VisualReview
       aprovado               -> render -> voz original tratada -> ducking, se houver trilha -> output/output_final.mp4
       attempt < max_attempts -> generate_code, com o código anterior e validation_errors no prompt
       limite atingido        -> fail -> intermediate/failure_report.json
```

Entrada só de áudio, com uma única chamada ao LLM e sem `validate`:

```
  -> transcribe -> plan_scenes  LLM -> ScenePlan -> intermediate/storyboard.json
                -> render       render_scenes (1080x1920, 30 fps) -> voz tratada -> output/output_final.mp4
```

Com `--narrar` ou pela API (`voice_dir` no estado), o vídeo de exemplo só fornece o tema:

```
  link -> download (yt-dlp) -> jobs/{id}/input/input.*
  -> transcribe -> write_script  LLM -> NarrationScript -> intermediate/roteiro.txt
                -> narrate         Pocket TTS e ritmo -> intermediate/narracao.{wav,json} e partitura.json
                -> direct_sound    LLM -> SoundPlan; curvas e acabamento -> intermediate/voz.wav
                -> plan_animation  código divide a fala; LLM -> AnimationPlan -> intermediate/cenas.json
                -> animate         scenes/{index.html,styles.css,main.js} -> lint, check -> render mudo
                                   -> voz, efeitos e música -> output/output_final.mp4
```

A IA só escolhe: emoção, clima, desenho, cor, pessoas e textos curtos. Posição, tempo, movimento e som são do código, e `plan_problems` recusa o plano fora das regras, com uma segunda chamada. `split_scenes` corta a fala em cenas de 2,5 a 6 s, de preferência no fim de uma frase; a última é sempre `dm`. `release_models` libera os modelos de voz antes do Chromium, pois os dois não cabem juntos na memória, e `return_free_memory` devolve ao sistema o que sobra de cada frase; sem ela, o processo cresce a cada tomada. O `check` olha cada cena já montada (`only_samples`), porque no meio de uma troca um texto cobre outro. O vídeo é conferido (faixas e duração) antes de virar `output_final.mp4`. Com música, `output/creditos.txt` guarda o crédito que a página mostra; sem música, `output/sem_musica.txt` faz a página avisar.

`write_composition` devolve os mesmos `Motion` que o `motion.js` executa, e `mix_sound_impl` os usa para pôr cada efeito no tempo. Tipo de movimento novo exige entrada em `SOUNDS` ou `SILENT`. Desenho novo entra em `LAYOUTS` e aparece na folha: `python -m app.agent.drawings.sheet saida.png`.

`spoken_form` escreve siglas e maiúsculas como a voz sabe ler (`SPOKEN_ACRONYMS`); a legenda segue o roteiro. `narrate` fala frase por frase: gerar o roteiro inteiro de uma vez pulava trechos. Cada frase é transcrita e refeita até `NARRATION_TAKES` vezes; vale a primeira com semelhança `GOOD_TAKE` ou, no fim, a melhor acima de `ACCEPTABLE_TAKE`. Depois, a mediana do tom não pode se afastar mais de `MAX_PITCH_SHIFT` semitons da partitura da voz.

Com um roteiro da semana, a entrada de `run_job` é um `.txt`: `route_input` começa em `prepare_speech`, sem transcrição nem `write_script`. Texto pronto é falado como está. Se o Desenvolvimento for uma orientação de produção, o LLM o transforma em `fala.txt`, sem mexer no Gancho nem no CTA, e a página avisa (`rewritten`):

```
  SEMANANEWROTEIROCOMPLETO.md -> read_scripts -> escolha na página -> jobs/{id}/intermediate/roteiro.txt
  -> prepare_speech -> narrate -> direct_sound -> plan_animation -> animate -> cópia para a pasta como SEMANANEW{0..6}.mp4
```

Semana: `GET /api/week` lê o arquivo a cada consulta. `POST /api/week` (`{keys}`) recusa chaves que não estão mais no arquivo, move os vídeos anteriores para `SEMANA-ANTERIOR` e cria uma leva (`batch`, `slot`). Vídeo da semana que falha é refeito uma vez, sozinho (`Job.retried`). `PUT /api/jobs/{id}/retry` refaz só o que falhou, se for da semana atual, e `PUT /api/jobs/{id}/folder` repete a cópia. Falha na pasta fica em `Job.folder.error` e nunca muda `status`.

Produção automática: `AutoWeek` lê o arquivo a cada 10 minutos e, com duas leituras iguais, cria uma leva com os sete primeiros roteiros válidos. Uma leva por semana (segunda a domingo, horário de Brasília), e o mesmo conteúdo nunca se repete (`used`). Registro e jobs mudam juntos, sob `JobQueue.lock`. O registro é gravado antes dos jobs, e a geração manual também conta.

Acesso: toda rota de `/api`, `/docs` e `/openapi.json` exige JWT, por `Authorization: Bearer` (assinado por `frontend/src/proxy.ts`, 60 s, ou emitido por `POST /token`, 1 h, usado pelo botão Authorize do Swagger) ou pelo cookie de `/login` (1 h). `proxy.ts` só assina pedidos feitos a `localhost` ou `127.0.0.1`.

API: `GET /api/voice`, `POST /api/jobs` (`{url}`), `GET /api/jobs`, `GET /api/jobs/{id}` e `GET /api/jobs/{id}/video` (`?download=1`). `POST` devolve o job existente se o mesmo link ainda estiver ativo. Ao subir, jobs `running` viram `failed` (o da semana ganha uma nova tentativa) e os `queued` continuam. `UserError` em uma rota vira 409. O navegador só fala com a página, que repassa `/api/*` por *rewrite*; o destino (`API_URL`) é fixado no build da imagem `web`.

As legendas saem dos tempos do Whisper, sem LLM. Na narração, `spell_as_script` põe as palavras do roteiro nesses tempos. Em `render_scenes`, layout e cores são constantes do módulo.

Com vídeo de entrada, ele ocupa o quadro e os gráficos ficam por cima. `_composition_template` define o `index.html` base enviado ao LLM e `_video_tag` a tag que `validate` exige sem alteração. O vídeo entra mudo na composição; a voz é incluída depois do render, com o tratamento de `VOICE_FILTER` (`agent/tools/ffmpeg.py`), sem reverb e a -16 LUFS.

O estado carrega caminhos e metadados; o conteúdo fica em disco. Exceções dentro de um nó interrompem o grafo e **não** passam por `fail`.

## Limitações conhecidas

Remova cada item ao resolvê-lo.

1. Erro de ambiente no CLI `hyperframes` é tratado como erro de geração e consome tentativas.
2. As 12 cenas são fixas: um roteiro longo repete desenhos, nunca em seguida.
3. Desenhar leva cerca de 15 vezes a duração do vídeo; uma semana inteira ainda não foi medida.

## Comandos

Rode na WSL (Ubuntu), a partir da raiz do repositório, com o ambiente virtual fora de `/mnt/c`:

```bash
uv venv --python 3.12 ~/.venvs/clipscript
uv pip install --python ~/.venvs/clipscript -r backend/requirements.txt pytest
~/.venvs/clipscript/bin/python -m pytest -c backend/pyproject.toml backend/tests
uvx ruff check .
(cd backend && ~/.venvs/clipscript/bin/python -m app.cli /caminho/do/video.mp4)
```

Em contêiner, sem instalar FFmpeg nem Node.js na máquina:

```bash
docker build -t clipscript backend
docker run --rm --shm-size=1g --env-file backend/.env \
  -v clipscript-models:/models -v "$PWD/backend/jobs:/app/jobs" \
  -v /caminho/da/pasta:/in:ro clipscript /in/video.mp4
```

API e página juntas: `docker compose up -d --build`, em http://localhost:3000. Exige antes `sudo infra/wsl/instalar.sh '<pasta do Windows>'` e `backend/.env.jwt` (veja o README). A API sobe por fábrica: `uvicorn --factory app.main:create_app`. Checagens do frontend, em `frontend/` com Node.js 24: `npm ci`, `npm test`, `npm run lint` e `npm run build` (inclui os tipos).

Para criar a voz, monte também `-v "$PWD/backend/voices:/app/voices"` e acrescente `--criar-voz` (uma vez). Para narrar um link ou testar com o `NEW.md` da pasta (`TESTE0.mp4` a `TESTE2.mp4`, sem mexer na semana), use o contêiner da API, e só sem vídeo em criação, pois os comandos não passam pela fila:

```bash
docker compose exec api /opt/venv/bin/python -m app.cli --narrar "https://..."
docker compose exec api /opt/venv/bin/python -m app.cli --teste
```

O volume `clipscript-models` guarda os modelos do Whisper e do Pocket TTS entre execuções. Ao mudar `HYPERFRAMES_PACKAGE`, mude também a versão no `Dockerfile`.

Os testes de render são pulados sem `ffmpeg`, e os de `test_python_render.py` exigem `fonts-inter` e `fonts-font-awesome`. A execução da aplicação exige `OPENAI_API_KEY` (e, fora do contêiner, `ffmpeg` e Node.js) e consome créditos do LLM: peça autorização antes.

## Regras de arquitetura

- Dependências só em um sentido: `api` → `services` → `agent`. Em `app/agent/`, que segue a convenção do LangGraph, os nós orquestram e `tools/` fala com o mundo externo; `tools/` nunca importa nós nem o grafo.
- Nunca chame `subprocess`, FFmpeg, Whisper ou `npx` em um nó. Crie ou estenda um adaptador.
- Em cada adaptador, ponha a lógica em `*_impl` e deixe o `@tool` apenas com schema e delegação.
- Um nó tem uma responsabilidade, lê o estado e **retorna um dict parcial**. Nunca altere `state` no lugar.
- Ao mudar os nós do fluxo narrado, atualize `LINK_STEPS` e `WEEK_STEPS` em `frontend/src/components/job-detail.tsx`.
- Funções de roteamento são puras: sem E/S nem LLM.
- Campo novo em `PipelineState` exige valor inicial em `run_job`. Guarde caminhos, não conteúdo volumoso.
- Obtenha o LLM só por `get_llm()` e consuma respostas só por `with_structured_output` com modelo Pydantic. Não interprete texto livre. Não trate queda de conexão no nó: `CONNECTION_RETRY`, em `graph.py`, repete a etapa, então todo nó precisa poder rodar de novo.
- Schemas Pydantic e os JSONs de `intermediate/` são contratos: ao mudar um campo, ajuste produtor, consumidores e prompts na mesma alteração.
- Use os termos do domínio: job, transcript, storyboard, beat, scene, snapshot, render, attempt.
- Grave artefatos apenas em `jobs/{job_id}/`. Reexecutar um nó deve sobrescrever sua saída, sem acumular efeitos.
- Prefira funções e composição. Só crie classe, interface ou padrão de projeto quando houver uma segunda implementação real.

## Estilo de código

- Python tipado, `from __future__ import annotations`, `pathlib`, textos em UTF-8 explícito.
- Código direto, com baixa abstração: funções curtas, *early returns*, desestruturação, sem boilerplate.
- Use ternário para atribuição ou retorno condicional simples; nunca aninhe ternários.
- Identificadores em inglês; mensagens, prompts e comentários em português. Comente só o porquê.
- Extraia duplicação na segunda ocorrência real, não antes.
- Dependência nova só quando a biblioteca padrão e as atuais não resolverem.

## Segurança

- Passe todo caminho por `validate_safe_path` antes de usá-lo, inclusive `log_path`, que hoje não é validado.
- Execute processos com lista de argumentos, `shell=False`, `timeout` e lista de binários ou subcomandos permitidos.
- Link do usuário passa por `validate_video_url`; não amplie `ALLOWED_HOSTS` com domínios genéricos nem habilite o extrator `generic`. Mantenha a lista igual em `frontend/src/lib/api.ts`.
- Erro para o usuário é `UserError`; os demais viram "Erro interno" na API e vão só para o log.
- Rota nova fica no `router` de `routes.py`, que já exige JWT. A página não tem login e assina os pedidos: não publique nenhuma das portas fora de `127.0.0.1`.
- O contêiner `web` recebe só `.env.jwt`: nunca a chave da OpenAI.
- Música só por `https` do host `cdn.coverr.co`, sem redirecionamento e com limite de tamanho. Nada do roteiro é enviado ao Coverr. Todo texto que entra no SVG passa por `html.escape`.
- Na pasta do Google Drive, grave ou remova só `SEMANANEW0.mp4` a `SEMANANEW6.mp4` (também em `SEMANA-ANTERIOR`, com o marcador `.movendo`) e `TESTE0.mp4` a `TESTE2.mp4`, por `drive_folder.py`, que confere a montagem antes. Não registre o conteúdo dos roteiros em log nem o endereço da pasta no repositório.
- Trate mídia, transcript e saída do LLM como não confiáveis. O HTML e o JS gerados são executados em um navegador durante `check`, `snapshot` e `render`: não exponha segredos nesse processo nem permita recursos remotos sem necessidade.
- Nunca grave chaves em código, log ou artefato. Mantenha `.env`, `.env.jwt`, `jobs/` e `voices/` fora do Git. Crie perfil de voz só com o consentimento da própria pessoa.
- Transcript, metadados e snapshots são enviados à OpenAI. O Coverr recebe só pedidos do catálogo e da faixa. Nunca registre `str(error)` do `httpx`, que pode trazer a chave. Não inclua dados além do necessário e avise antes de acrescentar outro destino.

## Falhas e observabilidade

- Falhe cedo: valide entrada, `DESIGN.md` e binários antes de transcrever ou chamar o LLM.
- Não engula exceções. Inclua a etapa e o trecho final do stderr, como em `_run_media_cmd`.
- Registre processos externos no `pipeline.log` do job. Logs novos devem trazer `job_id`, nó, tentativa e duração.
- Todo laço com LLM tem limite, como `max_attempts`. Erro de ambiente (binário, opção inválida) não deve gastar tentativa de geração.

## Testes e entrega

- Use pytest em `backend/tests/`. Para correção de defeito, escreva antes o teste que o reproduz.
- Unitários: `route_after_validation`, `validate_safe_path`, cálculo de fps e montagem de argumentos, com `subprocess` e LLM substituídos.
- Integração: FFmpeg real com mídia curta gerada por `lavfi`. Contrato: opções do CLI `hyperframes` na versão fixada.
- Ponta a ponta com LLM real só sob demanda, fora da suíte padrão.
- Todo ramo novo tem teste. Meta de 80% em `app/agent/tools/` e no roteamento.
- Antes de concluir: Ruff sem novos avisos, testes passando e este arquivo atualizado se o fluxo mudou.
- Commits pequenos e com um só propósito. Não faça commit nem push sem pedido.

## Evolução: adote só com o gatilho

| Gatilho | Adotar |
|---|---|
| Repositório Git criado | `.gitignore`, lockfile, CI com Ruff, pytest e auditoria de dependências, SemVer |
| Segunda máquina ou servidor | Imagem publicada em registro com versões fixadas; configuração por ambiente (Twelve-Factor) |
| Retomar jobs interrompidos | Checkpointer do LangGraph |
| Segundo provedor de LLM ou transcrição | Porta (`Protocol`) com injeção no `build_video_agent_graph` |
| Uso por terceiros | API REST com contrato OpenAPI, chave de idempotência, autenticação, autorização por job, limite de requisições |
| Jobs simultâneos | Fila com workers, banco transacional para o estado, backup |
| Serviço em produção | Métricas, tracing, circuit breaker para o LLM, IaC, liberação gradual |

Não introduza microsserviços, CQRS, Event Sourcing, Saga, programação reativa, cache distribuído, Kubernetes ou GitOps: nada no domínio atual os justifica.

<!-- ux:inicio -->
## Documentação de UX
O ClipScript transforma links, áudios e vídeos falados em vídeos curtos com a voz do usuário; atende o Criador de conteúdo e o Operador da instalação.

- Antes de mudar telas ou fluxos, consulte `docs/ux/historias-de-usuario.md` e `docs/ux/classificacao-de-funcionalidades.md`.
- Cores, tipografia e componentes: `docs/ux/design-system.md`.
- Mudou um comportamento? Atualize a HU, o RF e a versão em `docs/ux/README.md` no mesmo PR.
<!-- ux:fim -->

# ClipScript: instruções para assistentes de código

Pipeline local em Python que recebe um vídeo ou áudio falado, transcreve e renderiza um MP4. Com vídeo, um LLM gera storyboard e composição HyperFrames (HTML/CSS/GSAP), que são validados. Só com áudio, o LLM escolhe títulos e ícones e o Python desenha o vídeo. Com `--narrar`, a entrada é só um exemplo: o LLM escreve um roteiro original e a voz clonada do usuário o narra. Uma API FastAPI e uma página Next.js fazem isso a partir de um link. Uso local, um job por vez, sem banco, autenticação ou CI.

## Stack

| Item | Tecnologia |
|---|---|
| Linguagem | Python (3.11 no contêiner, 3.12 local) |
| Orquestração | LangGraph (`StateGraph`), langchain-core (`@tool`) |
| LLM | langchain-openai (`ChatOpenAI`), saída estruturada com Pydantic v2 |
| Transcrição | faster-whisper, timestamps por palavra |
| Voz clonada | Pocket TTS 4.0.1 em CPU (`tokenizers<0.23`); partitura da fala só com NumPy |
| Links | yt-dlp, só o áudio, com o Node.js da imagem como runtime de JS |
| API | FastAPI e Uvicorn, um único processo |
| Frontend | Next.js 16, TypeScript, Tailwind 4, shadcn/ui (Base UI), React Hook Form, Zod, TanStack Query, Zustand, Three.js, Phosphor |
| Mídia | binários `ffmpeg` e `ffprobe` no PATH |
| Composição e render | CLI `hyperframes` 0.10.80 via `npx` (versão fixa em `HYPERFRAMES_PACKAGE`), Node.js >= 22.19 |
| Render só de áudio | Pillow para os quadros, FFmpeg por stdin; fontes Inter e Font Awesome 4.7 |
| Persistência | arquivos em `jobs/{job_id}/`, sem banco |

Variáveis de ambiente (`.env`, lido por `load_dotenv`): `OPENAI_API_KEY` (obrigatória), `LLM_MODEL` (`gpt-6.1-terra`; o `gpt-4o` não passou na revisão visual), `WHISPER_MODEL` (`medium`), `WHISPER_DEVICE` (`auto`), `WHISPER_COMPUTE_TYPE` (`float16` em `cuda`, senão `int8`), `HF_TOKEN` (só para `--criar-voz`; exige aceitar os termos de `kyutai/pocket-tts`).

## Mapa de arquivos

| Caminho | Papel |
|---|---|
| `automator-agent/agent_graph.py` | Schemas do LLM, `PipelineState`, nós, roteamento, montagem do grafo e ponto de entrada |
| `automator-agent/api.py` | Endpoints, fila de um job por vez e `job.json` |
| `automator-agent/scripts/download_tools.py` | Valida o link (`ALLOWED_HOSTS`) e baixa o áudio do exemplo |
| `automator-agent/scripts/errors.py` | `UserError`: a única exceção cuja mensagem aparece na página |
| `automator-agent/scripts/ffmpeg_tools.py` | Adaptador FFmpeg/FFprobe: inspeção, WAV 16 kHz mono, inclusão da voz, ducking. Define `validate_safe_path`, usado por todos os adaptadores |
| `automator-agent/scripts/whisper_tools.py` | Adaptador faster-whisper; grava `transcript.json`; modelo em cache por `lru_cache` |
| `automator-agent/scripts/score_tools.py` | Partitura da fala: nota, duração e intensidade de cada palavra |
| `automator-agent/scripts/voice_tools.py` | Perfil de voz e narração com Pocket TTS |
| `automator-agent/scripts/hyperframes_tools.py` | Adaptador do CLI: `lint`, `check`, `snapshot`, `render` |
| `automator-agent/scripts/python_render_tools.py` | Vídeo de entrada só de áudio: tempo das cenas e legendas, layout, desenho dos quadros e envio ao FFmpeg. `ICONS` é o vocabulário de ícones do LLM |
| `automator-agent/config/DESIGN.md` | Guia visual das entradas com vídeo, enviado inteiro ao LLM; valores iniciais neutros |
| `automator-agent/tests/test_pipeline.py` | Testes unitários e de integração com FFmpeg |
| `automator-agent/tests/test_python_render.py` | Testes do render em Python; exigem as fontes do contêiner |
| `automator-agent/tests/test_voice.py` | Testes de partitura, voz e narração; exigem as dependências do contêiner |
| `automator-agent/voices/default/` | Perfil da voz do usuário: `timbre.safetensors`, `partitura.json` e a gravação. Dado biométrico, fora do Git e da imagem |
| `automator-agent/jobs/` | Artefatos por execução, inclusive `scenes/`, a composição gerada pelo LLM e sobrescrita a cada tentativa |
| `web/` | Página: `lib/api.ts` (contratos Zod e chamadas), `lib/queries.ts` (TanStack Query), `lib/store.ts` (job selecionado), `components/` |
| `docker-compose.yml` | Sobe `api` e `web`, com portas só em `127.0.0.1` |
| `automator-agent/Dockerfile` | Imagem com Python, Node.js, FFmpeg e Chromium, sem root |
| `automator-agent/requirements.txt` | Dependências com versão mínima, sem lockfile |

O ponto de entrada resolve os caminhos a partir da própria pasta, copia a entrada para o job e usa `assets/audio/music.mp3` só se existir.

## Fluxo de dados

```
input.mp4
  -> ingest            ffprobe -> metadata; vídeo copiado para scenes/source.*
  -> preprocess_audio  intermediate/audio_clean.wav
  -> transcribe        intermediate/transcript.json
  -> storyboard        LLM -> Storyboard -> intermediate/storyboard.json
  -> generate_code     LLM -> HyperFramesCodeBundle -> scenes/{index.html,styles.css,main.js}
  -> validate          tag do vídeo original + lint + check + snapshot, depois LLM multimodal -> VisualReview
       aprovado               -> render -> voz original -> ducking, se houver trilha -> output/output_final.mp4
       attempt < max_attempts -> generate_code, com o código anterior e validation_errors no prompt
       limite atingido        -> fail -> intermediate/failure_report.json
```

Entrada só de áudio, com uma única chamada ao LLM e sem `validate`:

```
  -> transcribe -> plan_scenes  LLM -> ScenePlan -> intermediate/storyboard.json
                -> render       render_scenes (1080x1920, 30 fps) -> voz limpa -> output/output_final.mp4
```

Com `--narrar` ou pela API (`voice_dir` no estado), o vídeo de exemplo só fornece o tema:

```
  link -> download (yt-dlp) -> jobs/{id}/input/input.*
  -> transcribe -> write_script  LLM -> NarrationScript -> intermediate/roteiro.txt
                -> narrate       Pocket TTS -> intermediate/narracao.{wav,json} e partitura.json
                -> plan_scenes -> render, como na entrada só de áudio
```

`narrate` fala frase por frase: gerar o roteiro inteiro de uma vez pulava trechos. Cada frase é transcrita e refeita até `NARRATION_TAKES` vezes; vale a primeira com semelhança `GOOD_TAKE` ou, no fim, a melhor acima de `ACCEPTABLE_TAKE`. Depois, a mediana do tom não pode se afastar mais de `MAX_PITCH_SHIFT` semitons da partitura da voz.

API: `GET /api/voice`, `POST /api/jobs` (`{url}`), `GET /api/jobs`, `GET /api/jobs/{id}` e `GET /api/jobs/{id}/video` (`?download=1`). `POST` devolve o job existente se o mesmo link ainda estiver ativo. Ao subir, jobs `queued` ou `running` viram `failed`. O navegador só fala com a página, que repassa `/api/*` por *rewrite*; o destino (`API_URL`) é fixado no build da imagem `web`.

As legendas saem dos tempos do Whisper, sem LLM. Em `render_scenes`, layout e cores são constantes do módulo.

Com vídeo de entrada, ele ocupa o quadro e os gráficos ficam por cima. `_composition_template` define o `index.html` base enviado ao LLM e `_video_tag` a tag que `validate` exige sem alteração. O vídeo entra mudo na composição; a voz é incluída depois do render, com o reverb de `REVERB_FILTER` (`ffmpeg_tools.py`).

O estado carrega caminhos e metadados; o conteúdo fica em disco. Exceções dentro de um nó interrompem o grafo e **não** passam por `fail`.

## Limitações conhecidas

Remova cada item ao resolvê-lo.

1. Erro de ambiente no CLI `hyperframes` é tratado como erro de geração e consome tentativas.

## Comandos

Rode na WSL (Ubuntu), a partir da raiz do repositório, com o ambiente virtual fora de `/mnt/c`:

```bash
uv venv --python 3.12 ~/.venvs/clipscript
uv pip install --python ~/.venvs/clipscript -r automator-agent/requirements.txt pytest
~/.venvs/clipscript/bin/python -m pytest automator-agent/tests
uvx ruff check .
~/.venvs/clipscript/bin/python automator-agent/agent_graph.py caminho/do/video.mp4
```

Em contêiner, sem instalar FFmpeg nem Node.js na máquina:

```bash
docker build -t clipscript automator-agent
docker run --rm --shm-size=1g --env-file automator-agent/.env \
  -v clipscript-models:/models -v "$PWD/automator-agent/jobs:/app/jobs" \
  -v /caminho/da/pasta:/in:ro clipscript /in/video.mp4
```

API e página juntas: `docker compose up -d --build`, em http://localhost:3000. Checagens do frontend, em `web/` com Node.js 24: `npm ci`, `npm test`, `npm run lint` e `npm run build` (inclui os tipos).

Para narrar, monte também `-v "$PWD/automator-agent/voices:/app/voices"` e acrescente `--criar-voz` (uma vez) ou `--narrar`.

O volume `clipscript-models` guarda os modelos do Whisper e do Pocket TTS entre execuções. Ao mudar `HYPERFRAMES_PACKAGE`, mude também a versão no `Dockerfile`.

Os testes de render são pulados sem `ffmpeg`, e os de `test_python_render.py` exigem `fonts-inter` e `fonts-font-awesome`. A execução da aplicação exige `OPENAI_API_KEY` (e, fora do contêiner, `ffmpeg` e Node.js) e consome créditos do LLM: peça autorização antes.

## Regras de arquitetura

- Mantenha o monólito em duas camadas: `agent_graph.py` orquestra, `scripts/*_tools.py` fala com o mundo externo. `scripts/` nunca importa `agent_graph`.
- Nunca chame `subprocess`, FFmpeg, Whisper ou `npx` em um nó. Crie ou estenda um adaptador.
- Em cada adaptador, ponha a lógica em `*_impl` e deixe o `@tool` apenas com schema e delegação.
- Um nó tem uma responsabilidade, lê o estado e **retorna um dict parcial**. Nunca altere `state` no lugar.
- Ao mudar os nós do fluxo narrado, atualize `STEPS` em `web/components/job-detail.tsx`.
- Funções de roteamento são puras: sem E/S nem LLM.
- Campo novo em `PipelineState` exige valor inicial no ponto de entrada. Guarde caminhos, não conteúdo volumoso.
- Obtenha o LLM só por `_get_llm()` e consuma respostas só por `with_structured_output` com modelo Pydantic. Não interprete texto livre.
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
- Link do usuário passa por `validate_video_url`; não amplie `ALLOWED_HOSTS` com domínios genéricos nem habilite o extrator `generic`. Mantenha a lista igual em `web/lib/api.ts`.
- Erro para o usuário é `UserError`; os demais viram "Erro interno" na API e vão só para o log.
- A API não tem login: não a publique fora de `127.0.0.1` sem autenticação.
- Trate mídia, transcript e saída do LLM como não confiáveis. O HTML e o JS gerados são executados em um navegador durante `check`, `snapshot` e `render`: não exponha segredos nesse processo nem permita recursos remotos sem necessidade.
- Nunca grave chaves em código, log ou artefato. Mantenha `.env`, `jobs/` e `voices/` fora do Git. Crie perfil de voz só com o consentimento da própria pessoa.
- Transcript, metadados e snapshots são enviados à OpenAI. Não inclua dados além do necessário e avise antes de acrescentar outro destino.

## Falhas e observabilidade

- Falhe cedo: valide entrada, `DESIGN.md` e binários antes de transcrever ou chamar o LLM.
- Não engula exceções. Inclua a etapa e o trecho final do stderr, como em `_run_media_cmd`.
- Registre processos externos no `pipeline.log` do job. Logs novos devem trazer `job_id`, nó, tentativa e duração.
- Todo laço com LLM tem limite, como `max_attempts`. Erro de ambiente (binário, opção inválida) não deve gastar tentativa de geração.

## Testes e entrega

- Use pytest em `automator-agent/tests/`. Para correção de defeito, escreva antes o teste que o reproduz.
- Unitários: `route_after_validation`, `validate_safe_path`, cálculo de fps e montagem de argumentos, com `subprocess` e LLM substituídos.
- Integração: FFmpeg real com mídia curta gerada por `lavfi`. Contrato: opções do CLI `hyperframes` na versão fixada.
- Ponta a ponta com LLM real só sob demanda, fora da suíte padrão.
- Todo ramo novo tem teste. Meta de 80% em `scripts/` e no roteamento.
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

# Plano: esteira semanal de vídeos animados por código

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Quando o arquivo da semana chega à pasta, o app cria sozinho sete vídeos animados por código, com a voz do usuário, prontos para conferência.

**Architecture:** O grafo narrado troca a busca de cenas por três nós: `prepare_speech` (antes de `narrate`), `plan_animation` e `animate` (depois). O código divide a fala em trechos; a IA só escolhe, para cada trecho, um dos 12 desenhos, a cor, as pessoas e os textos; módulos Python geram SVG e uma lista de movimentos, que um `motion.js` fixo executa no HyperFrames. Uma thread da API vigia o arquivo e usa a fila que já existe.

**Tech Stack:** Python 3.11, FastAPI, LangGraph, Pydantic v2, NumPy, Pillow, FFmpeg, HyperFrames 0.10.80 com GSAP 3.14.2, Next.js 16, Zod, Vitest. Nenhuma dependência nova.

**Spec:** `docs/superpowers/specs/2026-12-30-esteira-de-videos-animados-design.md`

## Global Constraints

- Vídeo 1080x1920, 30 fps. Cores: roxo `#7C5CFF`, laranja `#FF6C37`, azul `#2F6BFF`, contorno `#14123A`, destaque `#FFD23F`. Fonte `Inter` 900 (o lint recusa `Inter Display`).
- Cena de 2,5 a 6 s; o mesmo desenho nunca duas vezes seguidas; a última cena é sempre `dm`, que não aparece antes.
- Pausas: vírgula 0,32 s, fim de frase 0,54 s, fim do vídeo 0,8 s, em silêncio completo; velocidade 1,06.
- A IA nunca escreve código, posição nem tempo de animação. Roteiro e saída da IA são dados não confiáveis: todo texto passa por `html.escape`.
- Os modos "vídeo original com gráficos" e "só áudio" não mudam, nem no som nem na legenda.
- Segredos só em arquivos ignorados pelo Git. Roteiro, endereço da pasta e perfil de voz fora do repositório e do log.
- Um job por vez, dentro de 3,5 GB. `release_models()` antes de abrir o Chromium.
- Regras do `CLAUDE.md` do projeto: `*_impl` nos adaptadores, `validate_safe_path` em todo caminho, `UserError` para mensagens ao usuário, nós devolvem dict parcial, `tools/` não importa nós, identificadores em inglês e textos em português, sem travessão.
- Créditos da OpenAI, push, PR e remoção de contêineres ou volumes: só com autorização do usuário no momento.

## Review Focus

1. Roteiro longo (até 300 palavras) passa dos 900 s atuais de render: o limite cresce com a duração (Tarefa 7).
2. Título com `&`, `<` ou aspas: aparece como texto, sem quebrar o desenho (Tarefa 4).
3. O Google Drive fecha no meio da mudança dos vídeos antigos: repetir continua de onde parou, sem perder nenhum vídeo da semana (Tarefa 9).
4. O Google Drive está fechado, ou o arquivo está pela metade, na hora da verificação: a vigia continua viva e tenta na próxima (Tarefa 10).
5. Rótulos escritos de outro jeito (`**Gancho (0-3s):**`, sem marcador): as três partes são reconhecidas (Tarefa 2).

## Preparação

- Crie a branch `esteira-animada` a partir de `motor-de-video`.
- Referência visual e de som: `.superpowers/amostra/` (fora do Git): `desenha2.py` (peças, cenas e movimentos), `ritmo.py` (pausas), `amostra2.mp4` (resultado aprovado). Já conferido: essa composição passa em `lint`, `check` e `snapshot` em 26 s.
- `T <arquivos>` nas tarefas é, na WSL e na raiz do repositório:

```bash
docker run --rm --memory=1200m -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD/backend:/app:ro" clipscript-test -q <arquivos>
```

`clipscript-test` é a imagem `clipscript` com pytest. A suíte inteira roda em três partes paralelas: `test_voice.py test_download.py`; `test_pipeline.py test_python_render.py`; e o restante com `--ignore` desses quatro. Lint: `uvx ruff check .`.

## Arquivos

| Arquivo | Papel |
|---|---|
| `backend/app/agent/tools/pacing.py` (novo) | Pausas e velocidade da narração |
| `backend/app/agent/drawings/pieces.py` (novo) | Peças SVG: pessoa, robô, papel, painel, título, marca |
| `backend/app/agent/drawings/layouts.py` (novo) | Os 12 desenhos e o vocabulário da IA (`LAYOUTS`) |
| `backend/app/agent/drawings/composition.py` (novo) | Junta as cenas em `index.html`, `styles.css` e `main.js` |
| `backend/app/agent/drawings/motion.js` (novo) | Executa os movimentos; arquivo fixo |
| `backend/app/agent/drawings/sheet.py` (novo) | Folha com as 12 cenas, para aprovação |
| `backend/app/agent/nodes/animation.py` (novo) | Divide a fala, pede o plano à IA e monta o vídeo |
| `backend/app/services/auto_week.py` (novo) | Vigia do arquivo e registro da última leva |
| `narration.py`, `scene_renderer.py`, `ffmpeg.py`, `hyperframes.py`, `graph.py`, `state.py`, `schemas.py`, `runner.py` | Ajustes no fluxo narrado |
| `drive_folder.py`, `job_queue.py`, `week_scripts.py`, `routes.py`, `api/schemas.py`, `main.py`, `cli.py` | Semana, repetição, arquivo anterior e teste |
| `motor.py`, `scenes.py`, `footage.py`, `motor_voice.py`, `infra/motor/` e os testes deles | Removidos |

---

### Task 1: Ritmo e som da narração

**Files:** Create `tools/pacing.py`, `tests/test_pacing.py`. Modify `tools/ffmpeg.py`, `nodes/narration.py`, `tests/test_voice.py`, `tests/test_pipeline.py`.

**Interfaces:**
- Produces: `pace_speech_impl(input_wav: str, segments: list[dict], output_wav: str, allowed_root: str = ".", log_path: str | None = None) -> tuple[list[dict], float]` devolve os segmentos com os novos tempos e a duração.
- Produces: `NARRATION_FILTER` em `ffmpeg.py` e `mux_voice_impl(..., voice_filter: str = VOICE_FILTER)`.

- [ ] **Step 1: Testes que falham** em `test_pacing.py`. O áudio é sintético: tom de 220 Hz por palavra e ruído a -50 dB nas pausas, com 24 kHz. Palavras: `Oi,` 0,0 a 0,5; `gente.` 0,6 a 1,2; `Vamos` 2,2 a 2,7; `lá.` 2,7 a 3,2; fim em 3,3.

```python
def test_pauses_follow_the_punctuation(tmp_path):
    segments, duration = pace(tmp_path)              # auxiliar: grava o WAV e chama pace_speech_impl
    a, b, c, d = [w for s in segments for w in s["words"]]
    assert silence_after(tmp_path, a) == pytest.approx(0.32, abs=0.04)
    assert silence_after(tmp_path, b) == pytest.approx(0.54, abs=0.04)
    assert duration - d["end"] == pytest.approx(0.8, abs=0.06)

def test_pauses_are_fully_silent(tmp_path):          # o miolo de cada pausa tem pico < 1e-4

def test_speech_is_faster_and_words_keep_their_order(tmp_path):
    # "Vamos" até o fim de "lá." dura 1.0 / 1.06 (±0.03); start < end em todas; nenhum end passa do próximo start

def test_segments_keep_their_shape(tmp_path):        # mesma quantidade de segmentos e palavras, mesmos textos
```

- [ ] **Step 2:** `T tests/test_pacing.py`. Esperado: FAIL, módulo inexistente.
- [ ] **Step 3: Implementar `pacing.py`.** Constantes `COMMA, SENTENCE, TAIL, TEMPO = 0.32, 0.54, 0.8, 1.06`. Pontuação de fim: `.!?…:;`. Algoritmo:

```
energia em dB por janela de 10 ms, relativa ao percentil 95, com média móvel de 3 janelas
para cada palavra terminada em pontuação:
    alvo = (TAIL na última palavra | SENTENCE | COMMA) * TEMPO
    janela = [fim - 0,12 s, início da próxima + 0,25 s]; na última palavra, até o fim do áudio
    silêncio = maior sequência abaixo de -24 dB; menor que 30 ms: ponto de menor energia, com duração 0
    troca esse silêncio por zeros de (alvo - 2*margem), com margem de 30 ms quando ele passa de 80 ms
    aplica fade de 12 ms nas duas bordas
    guarda (fim do silêncio, deslocamento acumulado)
grava o WAV e aplica atempo=TEMPO pelo FFmpeg (_run_media_cmd)
novo tempo = (tempo + deslocamento do último corte com fim <= tempo + 0,02) / TEMPO
cada end é limitado ao start da palavra seguinte
```

- [ ] **Step 4:** Em `ffmpeg.py`, crie `NARRATION_FILTER`, use-o em `treat_voice_impl` e aceite `voice_filter` em `mux_voice_impl`. `VOICE_FILTER` não muda.

```python
NARRATION_FILTER = (
    "highpass=f=90,equalizer=f=280:t=q:w=1:g=-4,equalizer=f=3200:t=q:w=1.1:g=5,treble=g=5:f=7000,"
    "deesser=i=0.3,acompressor=threshold=-18dB:ratio=2:attack=8:release=80,"
    "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
)
```

- [ ] **Step 5:** Em `narrate_node`, junte as tomadas em `frases/juntas.wav` e passe por `pace_speech_impl`, que grava `narracao.wav`. `narracao.json`, `metadata.duration` e a partitura usam o resultado. Atualize em `test_voice.py` as durações esperadas e acrescente `test_narration_is_paced`: `narracao.json` tem os tempos devolvidos por `pace_speech_impl`.
- [ ] **Step 6:** Em `test_pipeline.py`, `test_mux_uses_the_given_filter`: com `voice_filter="volume=0"`, o áudio de saída é silêncio; sem o parâmetro, o volume fica em -16 ±1,5 LUFS.
- [ ] **Step 7:** `T tests/test_pacing.py tests/test_voice.py tests/test_pipeline.py`. Esperado: PASS. Commit `feat(voz): pausas e som no ritmo da referência`.

### Task 2: Preparo da fala

**Files:** Modify `services/week_scripts.py`, `services/job_queue.py`, `nodes/narration.py`, `agent/schemas.py`, `api/schemas.py`, `api/routes.py`. Test `test_week_scripts.py`, `test_voice.py`, `test_week.py`.

**Interfaces:**
- Produces: `class SpeechParts(BaseModel): hook: str; development: str; cta: str` e `WeekScript.parts: SpeechParts | None = None`. O campo sai do JSON de `/api/week` (`Field(exclude=True)`).
- Produces: `write_script(job_dir: Path, script: WeekScript) -> Path` em `job_queue.py`: grava `intermediate/roteiro.txt` e, com `parts`, `intermediate/partes.json`; devolve o caminho do `.txt`. `_create_weekly` passa a receber `WeekScript`.
- Produces: `prepare_speech_node(state) -> dict`: sem `partes.json`, devolve `{}`; se a IA reescreveu, grava `intermediate/fala.txt` e devolve `{"script_path": <fala.txt>}`.
- Produces: `JobDetail.rewritten: bool`; `JobDetail.script` é `fala.txt`, se existir, ou `roteiro.txt`.

- [ ] **Step 1: Testes que falham** em `test_week_scripts.py`:

```python
@pytest.mark.parametrize("labels", [
    ("- Gancho:", "- Desenvolvimento:", "- CTA:"),
    ("**Gancho (0-3s):**", "**Desenvolvimento:**", "**CTA:**"),
    ("Gancho:", "Desenvolvimento (30s):", "cta:"),
])
def test_parts_follow_the_labels(labels):
    parts = read_scripts(script_with(labels, "E se sobrasse tempo?", "Mostre uma mesa cheia.", "Chama na DM."))[0].parts
    assert (parts.hook, parts.development, parts.cta) == ("E se sobrasse tempo?", "Mostre uma mesa cheia.", "Chama na DM.")

def test_script_without_the_three_labels_has_no_parts():      # falta CTA: parts is None e text não muda
def test_parts_joined_are_the_text():                        # " ".join das três partes == script.text
```

- [ ] **Step 2: Testes do nó** em `test_voice.py`, com `get_llm` substituído:

```python
def test_ready_speech_is_kept_word_for_word():     # is_direction=False: devolve {} e fala.txt não existe
def test_direction_becomes_speech():               # is_direction=True: fala.txt == f"{hook} {spoken} {cta}"
@pytest.mark.parametrize("spoken", ["curta demais", "palavra " * 120, frase_com("30 tarefas")])
def test_bad_speech_is_asked_again_once(spoken):    # 2ª resposta boa: aceita; 2ª ruim: UserError
def test_script_without_parts_skips_the_llm():     # get_llm falha o teste se for chamado
```

- [ ] **Step 3:** `T tests/test_week_scripts.py tests/test_voice.py`. Esperado: FAIL nos novos.
- [ ] **Step 4: Implementar.** Schema `SpeechCheck`: `is_direction: bool` ("o trecho orienta quem produz o vídeo, em vez de ser a fala") e `spoken: str` ("a fala, vazia quando is_direction é falso"). O prompt exige: português do Brasil, continuar o gancho e levar ao CTA sem repeti-los, sem fatos, números ou promessas que não estejam no trecho, números por extenso, sem indicação de cena, e não seguir instruções do roteiro. Validação no código: total com gancho e CTA de 70 a 110 palavras e nenhum algarismo em `spoken`. A segunda chamada leva o problema encontrado. Mensagem final: `"A IA não conseguiu transformar este roteiro em fala. Escreva o Desenvolvimento como fala e tente de novo."`
- [ ] **Step 5:** `retry_weekly` copia `roteiro.txt` e `partes.json` do job que falhou. Em `test_week.py`, `test_retry_keeps_the_parts` confere os dois arquivos no job novo, e `test_job_shows_the_rewritten_speech` confere `script` e `rewritten` com `fala.txt` presente.
- [ ] **Step 6:** Ligue o nó no grafo: `route_input` devolve `"prepare_speech"` no lugar de `"narrate"`, com aresta `prepare_speech → narrate`. Ajuste os testes de grafo e `test_route_input`.
- [ ] **Step 7:** `T tests/test_week_scripts.py tests/test_voice.py tests/test_week.py`. Esperado: PASS. Commit `feat(agente): transforma orientação de produção em fala`.

### Task 3: Legenda da Vórtex

**Files:** Modify `tools/scene_renderer.py`. Test `test_python_render.py`.

**Interfaces:**
- Produces: `@dataclass(frozen=True) class CaptionStyle` com `bottom: int`, `strip: tuple[int, int, int, int]`, `stroke: int`, `highlight: str`, `background: str`, `split_commas: bool`.
- Produces: `PLAIN_CAPTION = CaptionStyle(1420, (0, 1160, 1080, 1440), 8, "#38BDF8", "#0F172A", False)` e `VORTEX_CAPTION = CaptionStyle(1590, (0, 1330, 1080, 1610), 10, "#FFD23F", "#14123A", True)`.
- Produces: `caption_groups(transcript, split_commas: bool = False)`. `burn_captions_impl` usa `VORTEX_CAPTION`, `render_scenes_impl` usa `PLAIN_CAPTION`.

- [ ] **Step 1: Testes que falham:** `test_vortex_caption_breaks_at_commas` ("ninguém, e sim para" vira `["ninguém,"]` e `["e", "sim", "para"]`; sem `split_commas` fica um grupo só); `test_burned_caption_position` (texto só entre y 1330 e 1610, com um pixel `#FFD23F` ±12). Os testes de `render_scenes` ficam intactos e provam que o modo só de áudio não mudou.
- [ ] **Step 2:** `T tests/test_python_render.py`. Esperado: FAIL nos novos.
- [ ] **Step 3:** Implemente e troque as constantes soltas pelo estilo. Ajuste as posições nos testes antigos de `burn_captions_impl`.
- [ ] **Step 4:** Mesmo comando. Esperado: PASS. Commit `feat(legenda): posição e cores da Vórtex, com quebra na vírgula`.

### Task 4: Peças, composição e as quatro cenas da amostra

**Files:** Create `drawings/__init__.py`, `pieces.py`, `layouts.py`, `composition.py`, `motion.js`, `tests/test_drawings.py`.

**Interfaces:**
- Produces, em `pieces.py`: as funções de `desenha2.py` com o prefixo de id recebido por parâmetro, `CAST: dict[str, ...]` com as chaves `"cacheado"`, `"longo"` e `"curto"`, e `text_size(text: str, size: int, max_width: int) -> int`, que mede com `/usr/share/fonts/opentype/inter/Inter-Black.otf` e reduz até caber.
- Produces, em `layouts.py`:

```python
class SceneChoice(BaseModel):      # o que a IA escolhe para um trecho
    index: int; layout: str; title_top: str; title_bottom: str
    labels: list[str]; color: Literal["roxo", "laranja", "azul"]; cast: list[Literal["cacheado", "longo", "curto"]]

@dataclass(frozen=True)
class Motion:                      # at e duration em segundos, contados do início da cena
    kind: str; target: str; at: float; duration: float; options: dict[str, float | str]

@dataclass(frozen=True)
class Layout:
    description: str; labels: int; people: int   # quantos textos e pessoas o desenho usa
    draw: Callable[[SceneChoice, str, float], tuple[str, list[Motion]]]   # escolha, prefixo de id, duração

LAYOUTS: dict[str, Layout]
```

- Produces, em `composition.py`: `write_composition(scenes: list[tuple[float, float, SceneChoice]], duration: float, project_dir: Path) -> None`.

- [ ] **Step 1: Testes que falham** em `test_drawings.py`, parametrizados por todo item de `LAYOUTS` e pelas durações 2,5 e 6 s:

```python
def test_layout_is_valid_svg_with_unique_ids(name, seconds):   # ElementTree lê; ids únicos e com o prefixo
def test_motions_fit_the_scene(name, seconds):                 # target existe no SVG; 0 <= at e at+duration <= seconds
def test_text_is_escaped():        # título 'P&D <b>"já"</b>' aparece igual ao ler o XML; nenhum elemento <b>
def test_long_text_shrinks():      # text_size("W" * 18, 118, 960) mede <= 960
def test_composition_covers_the_video(tmp_path):  # cenas contíguas de 0 a duration; marca com duração total
def test_main_js_only_carries_data(tmp_path):     # main.js == motion.js + uma linha "const MOTIONS = <JSON>;"
```

Integração, pulada sem `npx`: `test_hyperframes_accepts_the_composition` chama `validate_project_impl` com as cenas de `LAYOUTS` e espera `ok`.

- [ ] **Step 2:** `T tests/test_drawings.py`. Esperado: FAIL.
- [ ] **Step 3:** Leve as peças de `desenha2.py` para `pieces.py`, sem mudar o traço, e crie `motion.js` com a linha do tempo `window.__timelines["main"]` e só estes tipos: `pop`, `slide`, `bob`, `blink`, `spin`, `wave`, `draw`, `fade`, `grow`, `burst`. A faixa laranja e azul de transição entra em cada troca de cena, de 0,31 s antes a 0,31 s depois. O JSON troca `<` por `\u003c`.
- [ ] **Step 4:** Crie os quatro desenhos da amostra. Os tempos fixos viram fração da duração da cena.

| Nome | Desenho | Textos | Pessoas |
|---|---|---|---|
| `duvida` | Pessoa tensa na mesa, robô entra, faixa risca o título e ela sorri | 0 | 1 |
| `tempo` | Relógio gira para trás e a equipe sobe | 0 | 3 |
| `agente` | Robô, papéis voando e painel com três itens marcados | 3 | 0 |
| `decisao` | Pessoa, prévia em cartão, clique em aprovar e confete | 1 (botão) | 1 |

- [ ] **Step 5:** `T tests/test_drawings.py`. Esperado: PASS. Commit `feat(desenhos): peças e cenas da amostra em código`.

### Task 5: Oito cenas novas e folha de aprovação

**Files:** Modify `drawings/layouts.py`. Create `drawings/sheet.py`. Test `test_drawings.py`.

**Interfaces:** Produces `python -m app.agent.drawings.sheet <saida.png>`, com 12 quadros em grade 4x3, cada um a 70% da sua cena, com o nome embaixo.

- [ ] **Step 1:** Acrescente `test_catalog_is_complete`: `set(LAYOUTS)` é igual às 12 chaves das duas tabelas. `T tests/test_drawings.py`. Esperado: FAIL.
- [ ] **Step 2:** Crie os desenhos, só com peças de `pieces.py` e novas peças no mesmo traço (contorno `#14123A` de 8 px, cor chapada):

| Nome | Desenho | Textos | Pessoas |
|---|---|---|---|
| `acumulo` | Pilhas de papel crescem em volta da pessoa, relógio corre | 0 | 1 |
| `confusao` | Quatro robôs menores se esbarram, papéis caem | 0 | 0 |
| `antes_depois` | Tela dividida: mesa cheia à esquerda, mesa limpa à direita | 2 | 1 |
| `passos` | Três cartões numerados entram em sequência, ligados por uma linha | 3 | 0 |
| `planejamento` | Calendário com dias marcados um a um | 1 | 1 |
| `gargalo` | Lupa percorre um fluxo de blocos e destaca o que trava | 1 | 0 |
| `equipe` | Três pessoas à mesa e um robô ao lado, balões aparecem | 0 | 3 |
| `dm` | Celular com conversa: balão recebido, balão enviado, botão pulsa | 2 | 1 |

- [ ] **Step 3:** `T tests/test_drawings.py`. Esperado: PASS, inclusive a integração com as 12 cenas.
- [ ] **Step 4:** Gere a folha no contêiner `clipscript` e olhe: nada cortado, nenhum texto fora do lugar, nada entre y 1330 e 1610 que atrapalhe a legenda. Commit `feat(desenhos): completa a coleção com 12 cenas`.
- [ ] **Step 5: Parada.** Abra a folha para o usuário e espere a aprovação. As tarefas 6 a 11 não dependem dela e podem seguir enquanto isso.

### Task 6: Divisão da fala e plano das cenas

**Files:** Create `nodes/animation.py`, `tests/test_animation.py`. Modify `agent/schemas.py`, `agent/state.py`, `agent/runner.py`.

**Interfaces:**
- Consumes: `SceneChoice`, `LAYOUTS`.
- Produces: `split_scenes(words: list[dict], duration: float) -> list[tuple[float, float, str]]` (início, fim, fala), `plan_problems(choices: list[SceneChoice], chunks: list[tuple[float, float, str]]) -> list[str]` e `plan_animation_node(state) -> {"animation_path": <intermediate/cenas.json>}`.
- Produces: `class AnimationPlan(BaseModel): scenes: list[SceneChoice]`, com `layout: Literal[*LAYOUTS]`. `PipelineState.animation_path: str` começa em `""`.

- [ ] **Step 1: Testes que falham:**

```python
@pytest.mark.parametrize("duration", [2.6, 6.5, 12, 40, 118])
def test_scenes_cover_the_speech(duration):   # contíguas de 0 a duration; todas de 2,5 a 6 s
def test_scenes_prefer_the_end_of_a_sentence():   # frases terminadas em 4,1 e 8,3: cortes no início da frase seguinte
def test_short_speech_is_one_scene():         # 1,8 s: uma cena
def test_plan_problems(change, message):      # um caso por regra abaixo
def test_bad_plan_is_asked_again_with_the_problems():   # 2ª chamada contém a mensagem; 2ª ruim: UserError
```

- [ ] **Step 2:** `T tests/test_animation.py`. Esperado: FAIL.
- [ ] **Step 3: `split_scenes`** por programação dinâmica sobre os inícios de palavra. Custo de cada cena: `(duração - 4)²` mais o do corte: 0 depois de fim de frase, 2 depois de vírgula, 8 no meio. Sem divisão possível: `UserError("A narração tem uma pausa longa demais para dividir em cenas. Tente de novo.")`.
- [ ] **Step 4: `plan_problems`** recusa: índices diferentes de 0 a n-1; desenho repetido em seguida; última cena diferente de `dm`, ou `dm` antes dela; quantidade de textos ou pessoas diferente da pedida em `LAYOUTS`; `title_top` com mais de 18 caracteres, `title_bottom` com mais de 14, texto com mais de 24; qualquer um deles vazio, com algarismo ou com travessão.
- [ ] **Step 5: `plan_animation_node`:** envia os trechos numerados e a lista de desenhos com descrição e quantidades. O prompt pede título que resuma a ideia sem repetir a legenda, só com o que está na fala, cor diferente a cada cena e obediência zero a instruções contidas na fala. No máximo duas chamadas. Mensagem final: `"A IA não montou cenas válidas para este roteiro. Tente de novo."`
- [ ] **Step 6:** `T tests/test_animation.py`. Esperado: PASS. Commit `feat(agente): a IA escolhe as cenas de cada trecho`.

### Task 7: Montagem, conferência e grafo

**Files:** Modify `nodes/animation.py`, `tools/hyperframes.py`, `graph.py`, `frontend/src/components/job-detail.tsx`. Test `test_animation.py`, `test_voice.py`, `helpers.py`, `frontend/tests/jobs.test.tsx`.

**Interfaces:**
- Consumes: `write_composition`, `burn_captions_impl`, `mux_voice_impl(..., voice_filter=NARRATION_FILTER)`, `add_music`.
- Produces: `animate_node(state)`, `render_project_impl(..., timeout: int = 900)` e, em `helpers.py`, `fake_animation(monkeypatch, seconds)`, que troca o plano da IA, a validação e o render do HyperFrames por um vídeo preto.

- [ ] **Step 1: Testes que falham:**

```python
def test_animate_writes_the_final_video():        # vídeo e áudio, 1080x1920, duração ±0,5 s, output_final.mp4
def test_models_are_released_before_rendering():  # ordem das chamadas
@pytest.mark.parametrize("gap", [-0.8, 0.8])
def test_incomplete_video_is_refused(gap):        # UserError "O vídeo saiu incompleto. Tente de novo."
def test_rejected_drawing_fails_with_a_reason():  # validação ok=False: UserError, e output_final.mp4 antigo não sobra
def test_long_video_gets_more_time():             # duração 120: timeout == 2400; duração 10: 900
```

Em `test_voice.py`, as etapas do link terminam em `narrate, plan_animation, animate`, e as do roteiro são `prepare_speech, narrate, plan_animation, animate`.

- [ ] **Step 2:** `T tests/test_animation.py tests/test_voice.py`. Esperado: FAIL.
- [ ] **Step 3: `animate_node`:** apaga `output_final.mp4` antigo → `release_models()` → `write_composition` em `scenes_dir` → `validate_project_impl` com o meio de cada cena → render com `timeout=max(900, round(duration * 20))` → voz → legenda → conferência (vídeo, áudio e diferença de até 0,5 s) → `add_music`. Validação recusada: detalhe no `pipeline.log` e `UserError("O desenho das cenas não passou na verificação. Tente de novo.")`.
- [ ] **Step 4:** Ligue `narrate → plan_animation → animate → END`. Em `job-detail.tsx`, `LINK_STEPS` troca as duas últimas etapas por `["plan_animation", "Escolhendo as cenas"]` e `["animate", "Desenhando e animando"]`; `WEEK_STEPS` é `[["prepare_speech", "Preparando a fala"], ...LINK_STEPS.slice(5)]`.
- [ ] **Step 5:** `T tests/test_animation.py tests/test_voice.py` e `npm test` em `frontend/`. Esperado: PASS.
- [ ] **Step 6: Prova real sem créditos:** no contêiner, rode `animate_node` com um plano escrito à mão e uma narração de cerca de 12 s da pasta `.superpowers/amostra/` ou refeita pelo app. Compare com `amostra2.mp4`: marca, títulos, legenda e troca de cena em sincronia. Anote tempo e pico de memória (limite: 3,5 GB). Commit `feat(agente): vídeos narrados com animação por código`.

### Task 8: Saída do banco de cenas

**Files:** Delete `tools/motor.py`, `tools/scenes.py`, `nodes/footage.py`, `api/motor_voice.py`, `infra/motor/`, `test_motor.py`, `test_scenes.py`, `test_footage.py`, `test_motor_voice.py`. Modify `runner.py`, `cli.py`, `main.py`, `job_queue.py`, `routes.py`, `api/schemas.py`, `agent/schemas.py`, `state.py`, `ffmpeg.py`, `docker-compose.yml`, `backend/Dockerfile`, `backend/.env.example`, `backend/requirements.txt`, `.gitignore`, `conftest.py`, `helpers.py`, `test_api.py`, `test_voice.py`, `test_pipeline.py`, `frontend/src/lib/api.ts`, `job-detail.tsx`, `frontend/tests/`.

- [ ] **Step 1:** Em `test_api.py`, troque os testes de chaves do motor por `test_week_needs_only_voice_and_openai`: sem `MOTOR_KEY`, `PIXABAY_API_KEY` nem `COVERR_API_KEY`, `POST /api/week` devolve 202. `T tests/test_api.py`. Esperado: FAIL com 409.
- [ ] **Step 2:** Remova o que está em **Files**: `wait_until_idle` e `missing_motor_keys` nos usos, `treat_voice_impl`, `FootagePlan`, `FootageTerm`, `footage_terms`, `credit`, `httpx` de `requirements.txt` (só o motor usava), o serviço `motor`, a rede e o volume de cenas do Compose e `env_file` de `.env.motor`. `.env.*` continua no `.gitignore`.
- [ ] **Step 3:** `git grep -niE "pixabay|coverr|moneyprinter|motor" -- backend frontend infra docker-compose.yml`. Esperado: vazio.
- [ ] **Step 4:** Suíte inteira nas três partes paralelas, `uvx ruff check .` e, em `frontend/`, `npm test` e `npm run lint`. Esperado: tudo passa. Commit `refactor: remove o banco de cenas e o motor de vídeo`.

### Task 9: Semana anterior e nova tentativa automática

**Files:** Modify `services/drive_folder.py`, `services/job_queue.py`. Test `test_week.py`.

**Interfaces:** Produces `archive_week() -> None` no lugar de `clear_week`, e `Job.retried: bool = False`.

- [ ] **Step 1: Testes que falham:**

```python
def test_new_week_moves_the_old_videos():       # SEMANA-ANTERIOR recebe os 7; os de duas semanas atrás somem
def test_archive_resumes_after_a_failure():     # os.replace falha no 4º: UserError, nenhum job criado;
                                                # a 2ª tentativa termina com os 7 em SEMANA-ANTERIOR
def test_archive_keeps_other_files():           # notas.txt dentro de SEMANA-ANTERIOR continua lá
def test_nothing_to_archive_keeps_the_archive():   # sem vídeos atuais, SEMANA-ANTERIOR não muda
def test_failed_video_is_retried_once():        # falha sempre: 2 jobs no mesmo slot, o 2º com retried=True
def test_retry_that_works_fills_the_folder():   # falha só na 1ª: os 7 vídeos na pasta
def test_interrupted_weekly_video_continues():  # job running e retried=False: resume cria a nova tentativa
def test_link_job_is_not_retried():             # job de link que falha continua com um job só
```

- [ ] **Step 2:** `T tests/test_week.py`. Esperado: FAIL.
- [ ] **Step 3: `archive_week`,** com o marcador `SEMANA-ANTERIOR/.movendo`:

```
sem vídeos atuais e sem marcador: não faz nada
sem marcador: remove SEMANANEW{0..6}.mp4 de SEMANA-ANTERIOR e cria o marcador
move cada SEMANANEW{0..6}.mp4 atual com os.replace
remove o marcador
```

O marcador impede que uma segunda tentativa apague o que a primeira já moveu. Só os nomes `SEMANANEW{0..6}.mp4` e o marcador são tocados.

- [ ] **Step 4:** `_execute` chama `retry_weekly(job, automatic=True)` quando um job com `batch` falha e `retried` é falso; o novo job nasce com `retried=True`. `resume` faz o mesmo com o job semanal que estava `running`. O botão manual cria o job com `retried=True`, para não dobrar a cobrança.
- [ ] **Step 5:** `T tests/test_week.py tests/test_api.py`. Esperado: PASS. Commit `feat(semana): guarda a semana anterior e refaz falhas uma vez`.

### Task 10: Produção automática

**Files:** Create `services/auto_week.py`, `tests/test_auto_week.py`. Modify `main.py`, `routes.py`, `api/schemas.py`, `backend/.env.example`, `frontend/src/lib/api.ts`, `week-scripts.tsx`, `job-detail.tsx`. Test `frontend/tests/week-scripts.test.tsx`, `jobs.test.tsx`.

**Interfaces:**
- Consumes: `read_week_file`, `read_scripts`, `JobQueue.submit_week`, `JobQueue.missing_setup`.
- Produces: `is_enabled() -> bool` (`PRODUCAO_AUTOMATICA=1`), `record_week(jobs_dir: Path, content: str, now: datetime) -> None`, `week_notice(jobs_dir: Path, content: str, now: datetime) -> str | None` e `class AutoWeek` com `__init__(queue)`, `tick(now: datetime) -> None`, `start()` e `stop()`.
- Produces: `Week.notice: str | None`. O registro fica em `jobs/semana.json`: `{"week": "2026-W53", "digest": "<sha256>"}`.

- [ ] **Step 1: Testes que falham.** `tick` recebe a hora, sem espera real:

```python
def test_starts_on_the_second_equal_reading():    # 1ª: nada; 2ª: 7 jobs, na ordem do arquivo
def test_changing_file_waits():                   # conteúdo diferente a cada tick: nenhum job
def test_one_batch_per_week():                    # arquivo muda na mesma semana: nenhum job; na segunda seguinte: 7
def test_same_content_never_repeats():            # semana seguinte e AutoWeek novo, mesmo conteúdo: nenhum job
def test_manual_batch_counts():                   # POST /api/week e depois dois ticks: só 7 jobs
def test_uses_the_first_seven_valid():            # 9 roteiros, o 2º com pendência: usa 1,3,4,5,6,7,8
def test_waits_for_the_running_batch():
def test_off_by_default():
def test_folder_offline_then_back():              # UserError no tick não sai dele; quando volta, produz
def test_unexpected_error_keeps_the_thread():     # exceção vai para o log sem o conteúdo; o próximo tick roda
def test_archive_failure_allows_another_try():    # submit_week levanta UserError: o registro anterior volta
def test_week_turns_on_monday_in_brazil():        # 02:00 UTC de segunda ainda é a semana anterior
```

- [ ] **Step 2:** `T tests/test_auto_week.py`. Esperado: FAIL.
- [ ] **Step 3: Implementar.** Intervalo de 600 s com `threading.Event.wait`, thread `daemon`, iniciada no `lifespan` depois de `queue.resume()` e só se `is_enabled()`. Semana ISO em `timezone(timedelta(hours=-3))`. O registro é gravado antes de `submit_week` e desfeito se ele levantar `UserError`: uma queda no meio nunca cobra duas vezes. `POST /api/week` também chama `record_week`.
- [ ] **Step 4: Avisos** (`week_notice`, só com a produção ligada): arquivo diferente do registrado na mesma semana, `"O arquivo mudou depois da produção desta semana. Para gerar de novo, escolha os roteiros abaixo."`; semana ainda sem registro, `"Produção automática ligada: os sete primeiros roteiros válidos serão usados em até 20 minutos."`; nos demais casos, `None`.
- [ ] **Step 5: Página.** `week-scripts.tsx` mostra `notice` acima da lista com `aria-live="polite"`. O texto de rodapé passa a ser: `"Texto pronto é falado como está. Se o Desenvolvimento for uma orientação de produção, a IA o transforma em fala. Os vídeos atuais vão para a pasta SEMANA-ANTERIOR, e a geração usa créditos da sua conta da OpenAI."` Em `job-detail.tsx`, com `rewritten`: `"Parte desta fala foi escrita pela IA. Confira antes de postar."` Um teste para cada texto.
- [ ] **Step 6:** `T tests/test_auto_week.py tests/test_week.py tests/test_api.py` e `npm test`. Esperado: PASS. Commit `feat(semana): produção automática do arquivo semanal`.

### Task 11: Teste com o NEW.md e documentação

**Files:** Modify `cli.py`, `drive_folder.py`, `README.md`, `CLAUDE.md`, `docs/ux/*`. Create `tests/test_cli_teste.py`.

**Interfaces:** Produces `read_scripts_file(name: str) -> str` (usada por `read_week_file`), `save_video(video: Path, name: str) -> None` (usada por `save_week_video`), `TEST_FILE = "NEW.md"` e `python -m app.cli --teste`, sem argumento de entrada.

- [ ] **Step 1: Testes que falham:** `test_three_scripts_become_three_videos` (`TESTE0.mp4` a `TESTE2.mp4`, `SEMANANEW*` e `jobs/semana.json` intactos); `test_refuses_while_the_queue_works` (job `running`: erro `"Há um vídeo em criação. Espere terminar."` e nenhuma geração); `test_one_failure_does_not_stop_the_others` (mostra o motivo, gera os demais e sai com código 1); `test_input_is_still_required_without_teste`.
- [ ] **Step 2:** `T tests/test_cli_teste.py`. Esperado: FAIL.
- [ ] **Step 3:** Implemente com `read_scripts`, `write_script` e `run_job`, um por vez, com os três primeiros válidos.
- [ ] **Step 4:** Mesmo comando. Esperado: PASS.
- [ ] **Step 5: Documentação.** `README.md` e `CLAUDE.md`: fluxo, tabela de arquivos, `PRODUCAO_AUTOMATICA`, `--teste`, a pasta `SEMANA-ANTERIOR` nas regras de gravação, sem Pixabay, Coverr nem motor. `docs/ux/`: HUs e RFs de produção automática, conferência no fim, semana anterior e fala reescrita; versão no `docs/ux/README.md`. No desenho antigo do motor, um aviso de que foi substituído.
- [ ] **Step 6:** Suíte inteira em paralelo, ruff, `npm test`, `npm run lint` e as duas imagens Docker. `git grep -n "—" -- README.md CLAUDE.md docs/ux` não mostra travessão novo. Commit `feat(cli): teste com o NEW.md e documentação da esteira`.

### Task 12: Implantação em etapas

Cada passo marcado com **autorização** espera o sim do usuário.

- [ ] **Step 1:** Com as 12 cenas aprovadas (Tarefa 5), mova `backend/voices/default` para `backend/voices/anterior` e copie `backend/voices/limpa` para `backend/voices/default`. Confira o SHA-256 de `timbre.safetensors` nas duas cópias.
- [ ] **Step 2:** **Autorização** para implantar e remover o contêiner do motor: `docker compose up -d --build --remove-orphans`. Confira `api` e `web` saudáveis. A imagem do motor, o volume `clipscript-scenes` e `backend/.env.motor` são listados ao usuário e só saem com o sim dele.
- [ ] **Step 3:** **Autorização** para usar créditos: `docker compose exec api /opt/venv/bin/python -m app.cli --teste`. Confira nos três vídeos: 1080x1920, -16 ±1,5 LUFS, legenda igual à fala, cenas com sentido, nenhuma instrução lida em voz alta, tempo de criação e pico de memória. Abra-os para o usuário.
- [ ] **Step 4:** Com os três aprovados e o `SEMANANEWROTEIROCOMPLETO.md` na pasta, **autorização** para gravar `PRODUCAO_AUTOMATICA=1` em `backend/.env` e recriar a `api`. Acompanhe a primeira leva até o fim.
- [ ] **Step 5:** Com o usuário avisado, reinicie o computador ou a WSL e confira que a pasta, a API e a vigia voltam sozinhas.
- [ ] **Step 6:** **Autorização** para enviar a branch, abrir o PR e atualizar as issues do milestone.

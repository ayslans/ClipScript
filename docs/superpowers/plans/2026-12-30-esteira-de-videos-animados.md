# Plano: esteira semanal de vídeos animados por código

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Quando o arquivo da semana chega à pasta, o app cria sozinho sete vídeos animados por código, com a voz do usuário, prontos para conferência.

**Architecture:** O grafo narrado troca a busca de cenas por quatro nós: `prepare_speech` (antes de `narrate`), `direct_sound`, `plan_animation` e `animate` (depois). Em `direct_sound`, a IA escolhe a emoção de cada frase e o clima da música, e o código aplica. O código divide a fala em trechos; a IA só escolhe, para cada trecho, um dos 12 desenhos, a cor, as pessoas e os textos; módulos Python geram SVG e uma lista de movimentos, que um `motion.js` fixo executa no HyperFrames. Uma thread da API vigia o arquivo e usa a fila que já existe.

**Tech Stack:** Python 3.11, FastAPI, LangGraph, Pydantic v2, NumPy e SciPy (já vêm com o `pocket-tts`), httpx, Pillow, FFmpeg, HyperFrames 0.10.80 com GSAP 3.14.2, Next.js 16, Zod, Vitest. Nenhuma dependência nova.

**Spec:** `docs/superpowers/specs/2026-12-30-esteira-de-videos-animados-design.md`

## Global Constraints

- Vídeo 1080x1920, 30 fps. Cores: roxo `#7C5CFF`, laranja `#FF6C37`, azul `#2F6BFF`, contorno `#14123A`, destaque `#FFD23F`. Fonte `Inter` 900 (o lint recusa `Inter Display`).
- Cena de 2,5 a 6 s; o mesmo desenho nunca duas vezes seguidas; a última cena é sempre `dm`, que não aparece antes.
- Pausas: vírgula 0,32 s, fim de frase 0,54 s, fim do vídeo 0,8 s, em silêncio completo; velocidade 1,06.
- Som: voz em -16 LUFS, música em -25 LUFS com volume fixo, vídeo final em -14,5 ±1 LUFS. Nada de `loudnorm` dinâmico na voz: ele cria oscilação.
- A IA nunca escreve código, posição, tempo de animação nem valor de som. Roteiro e saída da IA são dados não confiáveis: todo texto passa por `html.escape`.
- Os modos "vídeo original com gráficos" e "só áudio" não mudam, nem no som nem na legenda.
- Segredos só em arquivos ignorados pelo Git. Roteiro, endereço da pasta e perfil de voz fora do repositório e do log.
- Um job por vez, dentro de 3,5 GB. `release_models()` antes de abrir o Chromium.
- Regras do `CLAUDE.md` do projeto: `*_impl` nos adaptadores, `validate_safe_path` em todo caminho, `UserError` para mensagens ao usuário, nós devolvem dict parcial, `tools/` não importa nós, identificadores em inglês e textos em português, sem travessão.
- Créditos da OpenAI, push, PR e remoção de contêineres ou volumes: só com autorização do usuário no momento.

## Review Focus

1. Roteiro longo (até 300 palavras) passa dos 900 s atuais de render: o limite cresce com a duração (Tarefa 8).
2. Título com `&`, `<` ou aspas: aparece como texto, sem quebrar o desenho (Tarefa 4).
3. O Google Drive fecha no meio da mudança dos vídeos antigos: repetir continua de onde parou, sem perder nenhum vídeo da semana (Tarefa 10).
4. O Google Drive está fechado, ou o arquivo está pela metade, na hora da verificação: a vigia continua viva e tenta na próxima (Tarefa 11).
5. Coverr fora do ar, sem chave ou com resposta estranha: o vídeo sai mesmo assim, com faixa guardada ou sem música e com aviso (Tarefa 7).
6. Voz que treme depois do ajuste de emoção: a voz sem emoção é usada (Tarefa 3).
7. Rótulos escritos de outro jeito (`**Gancho (0-3s):**`, sem marcador): as três partes são reconhecidas (Tarefa 2).

## Preparação

- Crie a branch `esteira-animada` a partir de `motor-de-video`.
- Referência aprovada: `.superpowers/amostra/` (fora do Git). `desenha2.py`: peças SVG. `v7/desenha4.py`: camadas, câmera, títulos, transições e legenda. `v9/voz4.py` e `v9/limpa.py`: limpeza, volume e pausas. `v9/emo10.py`: emoção automática e brilho. `v9/treme.py`: medida do tremor. `v9/som9.py`: efeitos e mixagem. `v9/amostra6.mp4`: resultado aprovado.
- Já medido na amostra: as curvas automáticas deram tremor de 31 centésimos de semitom (35 na voz sem ajuste) e variação de 10,7 semitons; desenhar 11,8 s levou de 100 a 108 s. Já conhecido: o `check` do HyperFrames recusa a amostra por textos empilhados nos títulos (Tarefa 4 resolve).
- `T <arquivos>` nas tarefas é, na WSL e na raiz do repositório:

```bash
docker run --rm --memory=1200m -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD/backend:/app:ro" clipscript-test -q <arquivos>
```

`clipscript-test` é a imagem `clipscript` com pytest. A suíte inteira roda em três partes paralelas: `test_voice.py test_download.py`; `test_pipeline.py test_python_render.py`; e o restante com `--ignore` desses quatro. Lint: `uvx ruff check .`.

## Arquivos

| Arquivo | Papel |
|---|---|
| `backend/app/agent/tools/pacing.py` (novo) | Limpeza, volume entre palavras e pausas |
| `backend/app/agent/tools/emotion.py` (novo) | Curvas de emoção, brilho e acabamento da voz |
| `backend/app/agent/tools/music.py` (novo) | Catálogo e faixas do Coverr |
| `backend/app/agent/tools/effects.py` (novo) | Efeitos sonoros gerados e mixagem final |
| `backend/app/agent/nodes/sound.py` (novo) | Pede emoção e clima à IA e finaliza a voz |
| `backend/app/agent/drawings/pieces.py` (novo) | Peças SVG: pessoa, robô, papel, painel, título por letra, partículas, anéis, marca |
| `backend/app/agent/drawings/layouts.py` (novo) | Os 12 desenhos e o vocabulário da IA (`LAYOUTS`) |
| `backend/app/agent/drawings/composition.py` (novo) | Junta cenas, transições e legenda em `index.html`, `styles.css` e `main.js` |
| `backend/app/agent/drawings/motion.js` (novo) | Executa os movimentos; arquivo fixo |
| `backend/app/agent/drawings/sheet.py` (novo) | Folha com as 12 cenas, para aprovação |
| `backend/app/agent/nodes/animation.py` (novo) | Divide a fala, pede o plano à IA e monta o vídeo |
| `backend/app/services/auto_week.py` (novo) | Vigia do arquivo e registro da última leva |
| `narration.py`, `ffmpeg.py`, `hyperframes.py`, `graph.py`, `state.py`, `schemas.py`, `runner.py` | Ajustes no fluxo narrado |
| `drive_folder.py`, `job_queue.py`, `week_scripts.py`, `routes.py`, `api/schemas.py`, `main.py`, `cli.py` | Semana, repetição, arquivo anterior e teste |
| `motor.py`, `scenes.py`, `footage.py`, `motor_voice.py`, `infra/motor/` e os testes deles | Removidos |

---

### Task 1: Limpeza, volume e ritmo da narração

**Files:** Create `tools/pacing.py`, `tests/test_pacing.py`. Modify `nodes/narration.py`, `tests/test_voice.py`.

**Interfaces:**
- Produces: `TEMPO = 1.06` e `pace_speech_impl(input_wav: str, segments: list[dict], output_wav: str, allowed_root: str = ".") -> tuple[list[dict], float]`. O WAV sai em 24 kHz **antes** da velocidade; os tempos e a duração devolvidos já são os de **depois** dela. A Tarefa 3 aplica `atempo`.

- [ ] **Step 1: Testes que falham** em `test_pacing.py`. Áudio sintético de 24 kHz: tom de 220 Hz por palavra e ruído a -50 dB nas pausas. Palavras: `Oi,` 0,0 a 0,5; `gente.` 0,6 a 1,2; `Vamos` 2,2 a 2,7, 10 dB mais baixa; `lá.` 2,7 a 3,2; fim em 3,3.

```python
def test_pauses_follow_the_punctuation(tmp_path):
    segments, duration = pace(tmp_path)              # auxiliar: grava o WAV e chama pace_speech_impl
    a, b, c, d = [w for s in segments for w in s["words"]]
    assert silence_after(tmp_path, a) / TEMPO == pytest.approx(0.32, abs=0.05)
    assert silence_after(tmp_path, b) / TEMPO == pytest.approx(0.54, abs=0.05)
    assert duration - d["end"] == pytest.approx(0.8, abs=0.08)

def test_pauses_are_fully_silent(tmp_path):          # o miolo de cada pausa tem pico < 1e-4
def test_quiet_word_is_levelled(tmp_path):           # diferença entre "Vamos" e "lá." cai de 10 para menos de 4 dB
def test_words_keep_their_order(tmp_path):           # start < end em todas; nenhum end passa do próximo start
def test_segments_keep_their_shape(tmp_path):        # mesma quantidade de segmentos e palavras, mesmos textos
def test_silent_audio_is_refused(tmp_path):          # UserError, sem divisão por zero
```

- [ ] **Step 2:** `T tests/test_pacing.py`. Esperado: FAIL, módulo inexistente.
- [ ] **Step 3: Implementar,** levando de `v9/limpa.py` e `v9/voz4.py` com os valores aprovados:

```
limpeza: limpa(forca=0.9, piso_db=-14), sem WPE
volume: nivela(forca=1, maxi=13 dB, janela=0,11 s)
pausas, para cada palavra terminada em , . ? ! : ; …
    alvo = (0,8 na última | 0,54 no fim de frase | 0,32 na vírgula) * TEMPO
    procura de fim-0,1 s até início da próxima+0,2 s, na energia ANTES de igualar o volume
    silêncio = maior sequência abaixo de -23 dB; menor que 30 ms: ponto de menor energia, com duração 0
    saída da palavra com fade em cosseno de até 60 ms; 50 ms preservados e fade de 30 ms antes da próxima
novo tempo = (tempo + deslocamento acumulado) / TEMPO; cada end é limitado ao start seguinte
```

- [ ] **Step 4:** Em `narrate_node`, junte as tomadas em `frases/juntas.wav` e passe por `pace_speech_impl`, que grava `narracao.wav`. `narracao.json` e `metadata.duration` usam o resultado. Atualize as durações em `test_voice.py` e acrescente `test_narration_is_paced`: `narracao.json` tem os tempos devolvidos por `pace_speech_impl`.
- [ ] **Step 5:** `T tests/test_pacing.py tests/test_voice.py`. Esperado: PASS. Commit `feat(voz): limpeza, volume e pausas da amostra aprovada`.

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

### Task 3: Emoção, nitidez e direção de som

**Files:** Create `tools/emotion.py`, `nodes/sound.py`, `tests/test_emotion.py`. Modify `agent/schemas.py`, `agent/state.py`, `agent/runner.py`, `graph.py`, `tests/test_voice.py`.

**Interfaces:**
- Consumes: `narracao.wav`, `narracao.json` e `TEMPO` (Tarefa 1).
- Produces, em `emotion.py`:

```python
Emotion = Literal["curiosidade", "esperanca", "animacao", "confianca"]
def speech_units(words: list[dict]) -> list[tuple[int, int]]              # primeira e última palavra de cada unidade
def tremor(samples: np.ndarray) -> float                                  # centésimos de semitom, como em treme.py
def finish_voice_impl(input_wav: str, words: list[dict], emotions: list[Emotion] | None,
                      output_wav: str, allowed_root: str = ".", log_path: str | None = None) -> bool
    # grava 48 kHz com velocidade e tratamento; devolve False se usou a voz sem emoção
```

- Produces: `class SoundPlan(BaseModel): emotions: list[Emotion]; mood: str` e `direct_sound_node(state) -> {"voice_path": <intermediate/voz.wav>, "mood": str}`. `PipelineState.voice_path` e `mood` começam em `""`. A Tarefa 7 passa a lista de climas ao prompt; até lá, `mood` fica livre e sem uso.

- [ ] **Step 1: Testes que falham** em `test_emotion.py`. Voz sintética: 130 Hz com seis harmônicos, 24 kHz, 3 s, com vibrato natural de 0,3 semitom.

```python
def test_units_split_long_sentences_at_a_comma():   # 17 palavras com vírgula na 9ª: duas unidades; 8 palavras com vírgulas: uma
def test_question_ends_higher():        # último décimo da frase com "?" fica pelo menos 2 semitons acima do meio
def test_statement_ends_lower():        # "confianca": final pelo menos 1 semitom abaixo do início
def test_emotion_does_not_add_tremor(emotion):       # as quatro: tremor(depois) <= 1.1 * tremor(antes)
def test_unvoiced_parts_are_untouched():             # trecho de ruído igual ao original, fora 10 ms nas bordas
def test_shaky_result_falls_back():                  # tremor trocado por valor alto: devolve False e grava a voz neutra
def test_output_level_and_duration():                # -16 ±1 LUFS; duração = entrada / TEMPO ±0,05 s
```

Em `test_voice.py`, com `get_llm` substituído: `test_sound_plan_is_asked_again_once` (quantidade errada de emoções; a 2ª resposta boa é aceita) e `test_wrong_plan_twice_uses_confidence` (as faltantes viram `confianca`, sem falhar o vídeo).

- [ ] **Step 2:** `T tests/test_emotion.py tests/test_voice.py`. Esperado: FAIL nos novos.
- [ ] **Step 3: Implementar `emotion.py`** a partir de `v9/emo10.py`, sem mudar o método: marcas de ciclo pela semelhança com o ciclo anterior, em 96 kHz; período de cada ciclo tirado da própria voz, multiplicado só pela curva; trechos sem voz copiados. Curvas (posição na frase, semitons), ligadas por PCHIP e suavizadas em 180 ms:

```python
CURVES = {
    "curiosidade": [(0, 0), (.4, 1), (.8, 3.5), (.88, 1), (1, -2.5)],
    "esperanca":   [(0, .5), (.45, 1.5), (.6, 3.5), (.8, .6), (1, -2)],
    "animacao":    [(0, 1.5), (.35, 2.5), (.6, 3), (.8, 2.8), (1, -1.5)],
    "confianca":   [(0, .3), (.3, 1.5), (.5, .8), (.7, 2.6), (1, -3)],
}   # unidade terminada em "?": o último ponto vira (1, 4.5)
```

Unidade: frase; com mais de 9 palavras, dividida na primeira vírgula que deixe pelo menos 5 palavras de cada lado. Abertura: +4 dB no início, chegando a 0 em 1,9 s. Brilho: harmônicos da faixa de 2 a 5 kHz, filtrados entre 4,5 e 14 kHz, com mistura 0,2 (0,32 atrapalhou a compreensão). Filtro final, com ganho fixo medido antes e limitador em 0,84:

```python
FINISH_FILTER = (
    f"atempo={TEMPO},highpass=f=85,lowshelf=g=-4:f=200,equalizer=f=350:t=q:w=1:g=-3,"
    "equalizer=f=3000:t=q:w=1:g=4,treble=g=5:f=6500,deesser=i=0.3,"
    "acompressor=threshold=-20dB:ratio=2:attack=6:release=90,"
    "equalizer=f=250:t=q:w=1.2:g=-1.5,equalizer=f=4200:t=q:w=1.4:g=0.8,deesser=i=0.35"
)
```

- [ ] **Step 4: `direct_sound_node`:** envia as unidades numeradas com a descrição de cada emoção; pede variação ao longo do vídeo e obediência zero a instruções contidas na fala. Ligue `narrate → direct_sound → choose_terms`; a Tarefa 8 troca o destino. Ajuste os testes de grafo.
- [ ] **Step 5:** `T tests/test_emotion.py tests/test_voice.py`. Esperado: PASS.
- [ ] **Step 6: Prova com a voz real,** sem créditos: rode `finish_voice_impl` com `v6/r.wav` da amostra e as emoções curiosidade, esperança, animação e confiança. Esperado: tremor até 35, variação de tom de pelo menos 9 semitons e pelo menos 89% das palavras reconhecidas pelo Whisper, os valores de `emo10.py`. Commit `feat(voz): emoção por frase e nitidez sem tremor`.

### Task 4: Peças, composição e as quatro cenas da amostra

**Files:** Create `drawings/__init__.py`, `pieces.py`, `layouts.py`, `composition.py`, `motion.js`, `tests/test_drawings.py`.

**Interfaces:**
- Produces, em `pieces.py`: as peças de `desenha2.py` e, de `v7/desenha4.py`, `letras`, `anel`, `faiscas`, `particulas` e `sombra`, com o prefixo de id recebido por parâmetro, `CAST: dict[str, ...]` com as chaves `"cacheado"`, `"longo"` e `"curto"`, e `text_size(text: str, size: int, max_width: int) -> int`, que mede com `/usr/share/fonts/opentype/inter/Inter-Black.otf` e reduz até caber.
- Produces, em `layouts.py`:

```python
class SceneChoice(BaseModel):      # o que a IA escolhe para um trecho
    index: int; layout: str; title_top: str; title_bottom: str
    labels: list[str]; color: Literal["roxo", "laranja", "azul"]; cast: list[Literal["cacheado", "longo", "curto"]]

@dataclass(frozen=True)
class Motion:                      # at e duration em segundos, contados do início da cena
    kind: str; target: str; at: float; duration: float; options: dict[str, float | str]

@dataclass(frozen=True)
class Drawing:                     # quatro camadas SVG, da mais distante à mais próxima
    background: str; middle: str; front: str; title: str; motions: list[Motion]

@dataclass(frozen=True)
class Layout:
    description: str; labels: int; people: int   # quantos textos e pessoas o desenho usa
    draw: Callable[[SceneChoice, str, float], Drawing]   # escolha, prefixo de id, duração

LAYOUTS: dict[str, Layout]
```

- Produces, em `composition.py`: `write_composition(scenes: list[tuple[float, float, SceneChoice]], words: list[dict], duration: float, project_dir: Path) -> list[Motion]`. Devolve todos os movimentos, inclusive as transições, com `at` contado do início do **vídeo**; a Tarefa 7 usa essa lista para os efeitos sonoros.
- Produces: `caption_groups(words: list[dict]) -> list[list[dict]]` em `composition.py`. A legenda de `scene_renderer.py` (só áudio) não muda.

- [ ] **Step 1: Testes que falham** em `test_drawings.py`, parametrizados por todo item de `LAYOUTS` e pelas durações 2,5 e 6 s:

```python
def test_layout_is_valid_svg_with_unique_ids(name, seconds):   # ElementTree lê; ids únicos e com o prefixo
def test_motions_fit_the_scene(name, seconds):                 # target existe no SVG; 0 <= at e at+duration <= seconds
def test_text_is_escaped():        # título 'P&D <b>"já"</b>' aparece igual ao ler o XML; nenhum elemento <b>
def test_long_text_shrinks():      # text_size("W" * 18, 118, 960) mede <= 960
def test_composition_covers_the_video(tmp_path):  # cenas contíguas de 0 a duration; marca com duração total
def test_caption_breaks_at_punctuation():         # "ninguém, e sim para" vira ["ninguém,"] e ["e", "sim", "para"]; no máximo 4 palavras
def test_caption_follows_the_words(tmp_path):     # o destaque de cada palavra começa no start dela; texto escapado
def test_transitions_alternate():                 # chicote, íris, mergulho, chicote; nunca a mesma em seguida
def test_returned_motions_use_video_time():       # movimento da 2ª cena: at >= início da 2ª cena
def test_main_js_only_carries_data(tmp_path):     # main.js == motion.js + uma linha "const MOTIONS = <JSON>;"
```

Integração, pulada sem `npx`: `test_hyperframes_accepts_the_composition` chama `validate_project_impl` com as cenas de `LAYOUTS` e espera `ok`.

- [ ] **Step 2:** `T tests/test_drawings.py`. Esperado: FAIL.
- [ ] **Step 3:** Leve as peças para `pieces.py`, sem mudar o traço, e crie `motion.js` com a linha do tempo `window.__timelines["main"]` e só estes tipos, com os movimentos de `v7/desenha4.py`: `letters_fall`, `letters_slam`, `jump`, `pop`, `slide`, `bob`, `blink`, `spin`, `wave`, `draw`, `fade`, `grow`, `ring`, `sparks`, `particles`, `confetti`, `camera`, `shake`, `whip`, `iris`, `dive`. Profundidade das camadas na câmera: fundo 0,45, meio 0,85, frente 1,3, título 0,3. Anéis e faíscas usam `immediateRender: false`, senão aparecem antes da hora. O JSON troca `<` por `\u003c`.
- [ ] **Step 3b: Texto sem empilhar.** Cada letra do título é um só `<text>` com `paint-order: stroke`, e a sombra é filtro da camada. Se o contorno de uma letra cobrir a vizinha, use uma camada de contorno marcada com `data-layout-allow-overlap`. A legenda fica em um bloco com `data-track-kind="captions"`. Esperado: `check` sem nenhum `content_overlap`.
- [ ] **Step 4:** Crie os quatro desenhos da amostra. Os tempos fixos viram fração da duração da cena.

| Nome | Desenho | Textos | Pessoas |
|---|---|---|---|
| `duvida` | Pessoa tensa na mesa, robô entra, faixa risca o título e ela sorri | 0 | 1 |
| `tempo` | Relógio gira para trás e a equipe sobe | 0 | 3 |
| `agente` | Robô, papéis voando e painel com três itens marcados | 3 | 0 |
| `decisao` | Pessoa, prévia em cartão, clique em aprovar e confete | 1 (botão) | 1 |

- [ ] **Step 5:** `T tests/test_drawings.py`. Esperado: PASS. Desenhe a composição da amostra e compare 9 quadros com `v9/amostra6.mp4`. Commit `feat(desenhos): peças, movimento e cenas da amostra em código`.

### Task 5: Oito cenas novas e folha de aprovação

**Files:** Modify `drawings/layouts.py`. Create `drawings/sheet.py`. Test `test_drawings.py`.

**Interfaces:** Produces `python -m app.agent.drawings.sheet <saida.png>`, com 12 quadros em grade 4x3, cada um a 70% da sua cena, com o nome embaixo.

- [ ] **Step 1:** Acrescente `test_catalog_is_complete`: `set(LAYOUTS)` é igual às 12 chaves das duas tabelas. `T tests/test_drawings.py`. Esperado: FAIL.
- [ ] **Step 2:** Crie os desenhos, só com peças de `pieces.py` e novas peças no mesmo traço (contorno `#14123A` de 8 px, cor chapada):

Cada um usa as quatro camadas, título por letra, pelo menos um movimento de câmera e um momento de impacto (`shake` com `ring` ou `sparks`).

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
- [ ] **Step 5: Parada.** Abra a folha para o usuário e espere a aprovação. As tarefas 6 a 12 não dependem dela e podem seguir enquanto isso.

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

### Task 7: Música e efeitos sonoros

**Files:** Create `tools/music.py`, `tools/effects.py`, `tests/test_music.py`, `tests/test_effects.py`. Modify `nodes/sound.py`, `api/schemas.py`, `api/routes.py`, `frontend/src/lib/api.ts`, `job-detail.tsx`, `frontend/tests/jobs.test.tsx`.

**Interfaces:**
- Consumes: `mood` (Tarefa 3) e a lista de `Motion` de `write_composition` (Tarefa 4).
- Produces, em `music.py`:

```python
@dataclass(frozen=True)
class Track: id: str; moods: tuple[str, ...]; duration: float; url: str
def load_catalog_impl(cache_dir: str, now: float) -> list[Track]     # [] sem chave ou sem resposta
def pick_track(catalog: list[Track], mood: str, seconds: float, recent: list[str]) -> Track | None
def fetch_music_impl(mood: str, seconds: float, cache_dir: str, now: float) -> str | None
```

- Produces, em `effects.py`: `render_effects(motions: list[Motion], seconds: float) -> np.ndarray` (48 kHz, estéreo) e `mix_sound_impl(voice_wav: str, motions: list[Motion], music_path: str | None, seconds: float, output_wav: str, allowed_root: str = ".") -> None`.
- Produces: `JobDetail.credit` (já existe, lido de `output/creditos.txt`) e `JobDetail.without_music: bool`, verdadeiro quando existe `output/sem_musica.txt`.

- [ ] **Step 1: Testes que falham** em `test_music.py`, com `httpx.MockTransport` e sem rede:

```python
def test_catalog_is_read_in_pages_of_20():       # param page_size=20; para na página vazia; cabeçalho x-api-key
def test_catalog_is_reused_for_a_week():         # 2ª chamada no 6º dia: nenhuma requisição; no 8º: atualiza
def test_pick_matches_mood_and_length():         # clima certo e duration >= seconds; sem clima igual, usa qualquer uma longa
def test_pick_avoids_the_last_seven():           # todas recentes: devolve a menos recente
def test_only_https_from_coverr_is_downloaded(url):   # http, outro domínio, "cdn.coverr.co.evil.com", redirecionamento: recusados
def test_failure_uses_a_saved_track():           # 3 tentativas e depois a faixa guardada de uso mais antigo
def test_no_key_and_no_saved_track_is_none():
def test_only_seven_tracks_are_kept():           # e nenhum outro arquivo da pasta é apagado
def test_key_and_mood_stay_out_of_the_log():
def test_huge_or_invalid_file_is_refused():      # acima de 15 MB, ou sem áudio no ffprobe
```

- [ ] **Step 2: Testes que falham** em `test_effects.py`:

```python
def test_effect_follows_the_motion():            # "jump" em 2,0 s: silêncio antes, energia entre 2,0 e 2,2
def test_every_motion_kind_is_known():           # os tipos de motion.js têm som ou estão em SILENT
def test_effects_step_back_under_speech():       # mesmo efeito com e sem voz: pelo menos 6 dB a menos com voz
def test_mix_levels():                           # final -14,5 ±1 LUFS, pico <= 0,85, duração exata
def test_music_volume_is_steady():               # voz com pausas: a música varia menos de 1 dB nas pausas
def test_mix_works_without_music():
```

- [ ] **Step 3:** `T tests/test_music.py tests/test_effects.py`. Esperado: FAIL.
- [ ] **Step 4: `music.py`.** `GET https://api.coverr.co/audios` com `page` e `page_size=20` (100 estoura o tempo), limite de 20 s por chamada e três tentativas. Pasta `jobs/trilhas/`: `catalogo.json`, `usadas.json` e `<id>.mp3`, com `id` aceito só em `[A-Za-z0-9_-]+`. Faixa de `urls.preview_download`, só `https` e host exato `cdn.coverr.co`. Ignora itens com `is_premium`.
- [ ] **Step 5: `effects.py`,** levando os sons de `v9/som9.py`. Correspondência: `whip`, `slide` e `iris` usam vento; `letters_slam`, `shake` e `dive` usam impacto; `pop` e `jump` usam estalo; `ring` usa sino; `spin` usa cliques; os demais são silenciosos. O mesmo som não repete em menos de 60 ms. Mixagem: voz -16, música -25 com corte de 45% entre 1,2 e 4,2 kHz, entrada de 0,15 s e saída de 1 s, efeitos com recuo de 60% sob a fala, final em -14,5 LUFS e limitador em 0,84.
- [ ] **Step 6:** `direct_sound_node` envia à IA os climas do catálogo e aceita só um deles; catálogo vazio: `mood=""`, sem falhar.
- [ ] **Step 7: Página.** Com `without_music`: `"Este vídeo saiu sem música porque o Coverr não respondeu."` O crédito continua onde está. Um teste para cada.
- [ ] **Step 8:** `T tests/test_music.py tests/test_effects.py tests/test_voice.py` e `npm test`. Esperado: PASS. Commit `feat(som): música do Coverr por clima e efeitos por código`.

### Task 8: Montagem, conferência e grafo

**Files:** Modify `nodes/animation.py`, `tools/hyperframes.py`, `graph.py`, `frontend/src/components/job-detail.tsx`. Test `test_animation.py`, `test_voice.py`, `helpers.py`, `frontend/tests/jobs.test.tsx`.

**Interfaces:**
- Consumes: `write_composition`, `fetch_music_impl`, `mix_sound_impl` e `voice_path`.
- Produces: `mux_sound_impl(input_mp4: str, sound_wav: str, output_mp4: str, allowed_root: str = ".", log_path: str | None = None) -> str` em `ffmpeg.py`: copia o vídeo, grava o som em AAC 256k e não filtra nada.
- Produces: `animate_node(state)`, `render_project_impl(..., timeout: int = 900)` e, em `helpers.py`, `fake_animation(monkeypatch, seconds)`, que troca o plano da IA, a validação e o render do HyperFrames por um vídeo preto.

- [ ] **Step 1: Testes que falham:**

```python
def test_animate_writes_the_final_video():        # vídeo e áudio, 1080x1920, duração ±0,5 s, output_final.mp4
def test_models_are_released_before_rendering():  # ordem das chamadas
@pytest.mark.parametrize("gap", [-0.8, 0.8])
def test_incomplete_video_is_refused(gap):        # UserError "O vídeo saiu incompleto. Tente de novo."
def test_rejected_drawing_fails_with_a_reason():  # validação ok=False: UserError, e output_final.mp4 antigo não sobra
def test_long_video_gets_more_time():             # duração 120: timeout == 3000; duração 10: 900
def test_music_writes_the_credit():               # com faixa: creditos.txt; sem faixa: sem_musica.txt e nenhum crédito
```

Em `test_voice.py`, as etapas do link terminam em `narrate, direct_sound, plan_animation, animate`, e as do roteiro são `prepare_speech, narrate, direct_sound, plan_animation, animate`.

- [ ] **Step 2:** `T tests/test_animation.py tests/test_voice.py`. Esperado: FAIL.
- [ ] **Step 3: `animate_node`:** apaga `output_final.mp4` antigo → `release_models()` → `write_composition` em `scenes_dir` → `validate_project_impl` com o meio de cada cena → render com `timeout=max(900, round(duration * 25))` (medido: 9 s por segundo de vídeo) → música → `mix_sound_impl` → `mux_sound_impl` em arquivo parcial → conferência (vídeo, áudio e diferença de até 0,5 s) → `os.replace` para `output_final.mp4` → crédito ou aviso. Validação recusada: detalhe no `pipeline.log` e `UserError("O desenho das cenas não passou na verificação. Tente de novo.")`.
- [ ] **Step 4:** Ligue `narrate → direct_sound → plan_animation → animate → END`. Em `job-detail.tsx`, `LINK_STEPS` troca as duas últimas etapas por `["direct_sound", "Dando emoção à voz"]`, `["plan_animation", "Escolhendo as cenas"]` e `["animate", "Desenhando e animando"]`; `WEEK_STEPS` é `[["prepare_speech", "Preparando a fala"], ...LINK_STEPS.slice(5)]`.
- [ ] **Step 5:** `T tests/test_animation.py tests/test_voice.py` e `npm test` em `frontend/`. Esperado: PASS.
- [ ] **Step 6: Prova real sem créditos:** no contêiner, rode `animate_node` com um plano escrito à mão e uma narração de cerca de 12 s da pasta `.superpowers/amostra/` ou refeita pelo app. Compare com `v9/amostra6.mp4`: voz, movimento, legenda, efeitos e troca de cena em sincronia. Anote tempo e pico de memória (limite: 3,5 GB). Commit `feat(agente): vídeos narrados com animação por código`.

### Task 9: Saída do banco de cenas

O Coverr continua só em `tools/music.py`: `COVERR_API_KEY`, `httpx` e o crédito ficam.

**Files:** Delete `tools/motor.py`, `tools/scenes.py`, `nodes/footage.py`, `api/motor_voice.py`, `infra/motor/`, `test_motor.py`, `test_scenes.py`, `test_footage.py`, `test_motor_voice.py`. Modify `runner.py`, `cli.py`, `main.py`, `job_queue.py`, `routes.py`, `api/schemas.py`, `agent/schemas.py`, `state.py`, `ffmpeg.py`, `docker-compose.yml`, `backend/Dockerfile`, `backend/.env.example`, `.gitignore`, `scene_renderer.py`, `conftest.py`, `helpers.py`, `test_api.py`, `test_voice.py`, `test_pipeline.py`, `test_python_render.py`, `frontend/src/lib/api.ts`, `job-detail.tsx`, `frontend/tests/`.

- [ ] **Step 1:** Em `test_api.py`, troque os testes de chaves do motor por `test_week_needs_only_voice_and_openai`: sem `MOTOR_KEY`, `PIXABAY_API_KEY` nem `COVERR_API_KEY`, `POST /api/week` devolve 202. `T tests/test_api.py`. Esperado: FAIL com 409.
- [ ] **Step 2:** Remova o que está em **Files**: `wait_until_idle` e `missing_motor_keys` nos usos, `treat_voice_impl`, `burn_captions_impl` (só `footage.py` usava), `FootagePlan`, `FootageTerm`, `footage_terms`, o serviço `motor`, a rede e o volume de cenas do Compose e `env_file` de `.env.motor`. `.env.*` continua no `.gitignore`.
- [ ] **Step 3:** `git grep -niE "pixabay|moneyprinter|motor" -- backend frontend infra docker-compose.yml`. Esperado: vazio. `git grep -il coverr -- backend/app`. Esperado: só `tools/music.py`, `nodes/animation.py` e, se preciso, `api/`.
- [ ] **Step 4:** Suíte inteira nas três partes paralelas, `uvx ruff check .` e, em `frontend/`, `npm test` e `npm run lint`. Esperado: tudo passa. Commit `refactor: remove o banco de cenas e o motor de vídeo`.

### Task 10: Semana anterior e nova tentativa automática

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

### Task 11: Produção automática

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

### Task 12: Teste com o NEW.md e documentação

**Files:** Modify `cli.py`, `drive_folder.py`, `README.md`, `CLAUDE.md`, `docs/ux/*`. Create `tests/test_cli_teste.py`.

**Interfaces:** Produces `read_scripts_file(name: str) -> str` (usada por `read_week_file`), `save_video(video: Path, name: str) -> None` (usada por `save_week_video`), `TEST_FILE = "NEW.md"` e `python -m app.cli --teste`, sem argumento de entrada.

- [ ] **Step 1: Testes que falham:** `test_three_scripts_become_three_videos` (`TESTE0.mp4` a `TESTE2.mp4`, `SEMANANEW*` e `jobs/semana.json` intactos); `test_refuses_while_the_queue_works` (job `running`: erro `"Há um vídeo em criação. Espere terminar."` e nenhuma geração); `test_one_failure_does_not_stop_the_others` (mostra o motivo, gera os demais e sai com código 1); `test_input_is_still_required_without_teste`.
- [ ] **Step 2:** `T tests/test_cli_teste.py`. Esperado: FAIL.
- [ ] **Step 3:** Implemente com `read_scripts`, `write_script` e `run_job`, um por vez, com os três primeiros válidos.
- [ ] **Step 4:** Mesmo comando. Esperado: PASS.
- [ ] **Step 5: Documentação.** `README.md` e `CLAUDE.md`: fluxo, tabela de arquivos, `PRODUCAO_AUTOMATICA`, `--teste`, a pasta `SEMANA-ANTERIOR` nas regras de gravação, sem Pixabay nem motor, com o Coverr só para música e o crédito obrigatório no plano gratuito. `docs/ux/`: HUs e RFs de produção automática, conferência no fim, semana anterior, fala reescrita, emoção na voz e música; versão no `docs/ux/README.md`. No desenho antigo do motor, um aviso de que foi substituído.
- [ ] **Step 6:** Suíte inteira em paralelo, ruff, `npm test`, `npm run lint` e as duas imagens Docker. `git grep -n "—" -- README.md CLAUDE.md docs/ux` não mostra travessão novo. Commit `feat(cli): teste com o NEW.md e documentação da esteira`.

### Task 13: Implantação em etapas

Cada passo marcado com **autorização** espera o sim do usuário.

- [ ] **Step 1:** Com as 12 cenas aprovadas (Tarefa 5), mova `backend/voices/default` para `backend/voices/anterior` e copie `backend/voices/limpa` para `backend/voices/default`. Confira o SHA-256 de `timbre.safetensors` nas duas cópias.
- [ ] **Step 2:** **Autorização** para implantar e remover o contêiner do motor: `docker compose up -d --build --remove-orphans`. Confira `api` e `web` saudáveis. A imagem do motor, o volume `clipscript-scenes` e `backend/.env.motor` são listados ao usuário e só saem com o sim dele.
- [ ] **Step 3:** **Autorização** para usar créditos: `docker compose exec api /opt/venv/bin/python -m app.cli --teste`. Confira nos três vídeos: 1080x1920, -14,5 ±1 LUFS, tremor da voz dentro do limite, três músicas diferentes, crédito na página, legenda igual à fala, cenas com sentido, nenhuma instrução lida em voz alta, tempo de criação e pico de memória. Abra-os para o usuário.
- [ ] **Step 4:** Com os três aprovados e o `SEMANANEWROTEIROCOMPLETO.md` na pasta, **autorização** para gravar `PRODUCAO_AUTOMATICA=1` em `backend/.env` e recriar a `api`. Acompanhe a primeira leva até o fim.
- [ ] **Step 5:** Com o usuário avisado, reinicie o computador ou a WSL e confira que a pasta, a API e a vigia voltam sozinhas.
- [ ] **Step 6:** **Autorização** para enviar a branch, abrir o PR e atualizar as issues do milestone.

# Vídeo a partir de áudio, renderizado em Python: plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development ou superpowers:executing-plans para executar este plano tarefa a tarefa. Os passos usam caixas (`- [ ]`) para acompanhamento.

**Objetivo:** quando a entrada for só áudio, gerar um vídeo vertical com fundo em movimento, títulos, ícones e cenas que acompanham a fala, desenhado por código Python.

**Arquitetura:** o LLM faz uma única chamada e devolve só o conteúdo das cenas (início, título, ícone). O Python desenha cada quadro com Pillow e o envia ao FFmpeg. As legendas saem direto dos tempos do Whisper, sem LLM. Entrada com vídeo continua no caminho atual (HyperFrames).

**Stack:** Python 3.11, Pillow, FFmpeg, LangGraph, langchain-openai, Pydantic v2, fontes Inter e Font Awesome 4.7 (pacote Debian `fonts-font-awesome`).

**Spec:** não há documento separado. A spec é o pedido de 28/12/2026: "fundo em movimento, títulos, ícones e cenas que acompanham a fala" e "essa etapa deve ser renderizada via código, utilizando python".

**Viabilidade medida:** no contêiner atual, um protótipo com fundo, ícone, título e legenda gerou 10 s de vídeo 1080x1920 a 30 fps em 8,1 s. Os 20 ícones da Tarefa 1 existem na fonte.

## Restrições globais

- Só a API da OpenAI, por `_get_llm()` e `with_structured_output`. Modelo `gpt-6.1-terra`, sem `temperature`.
- Saída: 1080x1920, 30 fps, H.264 `yuv420p`, voz original limpa.
- Legendas na parte de baixo, centralizadas: base do bloco em y = 1420 (26% da altura, a partir da borda inferior), 92 px, negrito, até 4 palavras e 2 linhas.
- Título 104 px. Margens: 86 px nas laterais (8%), 230 px no topo (12%), 384 px na base (20%).
- Cores: fundo `#0F172A`, texto `#F8FAFC`, destaque `#38BDF8`. Contraste mínimo 4.5:1.
- `scripts/` nunca importa `agent_graph`. Todo caminho passa por `validate_safe_path`. Processos com lista de argumentos, `shell=False` e `timeout`.
- Identificadores em inglês; mensagens, prompts e comentários em português, sem travessão.
- A pasta não é um repositório Git: não há passos de commit. Antes da Tarefa 1, copie `automator-agent/` (sem `jobs/` e `.env`) para uma pasta de backup no scratchpad.
- Execução com LLM real só com autorização do usuário.

## Foco de revisão

1. Título longo ou palavra muito comprida: a fonte diminui até caber, nada sai da margem (Tarefa 1).
2. Cenas do LLM fora de ordem, repetidas ou além do fim do áudio: são normalizadas, sem trecho vazio (Tarefa 1).
3. Pausa longa na fala: a legenda some, em vez de ficar parada na tela (Tarefa 1).
4. Áudio sem fala reconhecida: erro claro antes de chamar o LLM (Tarefa 3).
5. FFmpeg falha no meio do render: erro com a mensagem do FFmpeg, sem travar (Tarefa 2).

## Arquivos

| Arquivo | Mudança |
|---|---|
| `automator-agent/scripts/python_render_tools.py` | Novo: layout, desenho dos quadros e envio ao FFmpeg |
| `automator-agent/tests/test_python_render.py` | Novo: testes desse módulo |
| `automator-agent/agent_graph.py` | Schema das cenas, nó `plan_scenes`, rota após a transcrição, escolha do renderizador |
| `automator-agent/tests/test_pipeline.py` | Testes da rota, do nó e do render só com áudio |
| `automator-agent/requirements.txt`, `Dockerfile` | Pillow e `fonts-font-awesome` |
| `automator-agent/config/DESIGN.md`, `CLAUDE.md` | Documentar os dois caminhos |

Comando de teste, usado em todas as tarefas (a partir da raiz, na WSL):

```bash
docker build -q -t clipscript automator-agent
docker run --rm -v "$PWD/automator-agent/tests:/app/tests:ro" --entrypoint bash clipscript -c \
  '/opt/venv/bin/pip install -q --target /tmp/pt pytest; PYTHONPATH=/tmp/pt /opt/venv/bin/python -m pytest -q -p no:cacheprovider tests'
```

---

### Tarefa 1: Tempo e layout

**Arquivos:** criar `scripts/python_render_tools.py` e `tests/test_python_render.py`; alterar `requirements.txt` (`pillow>=11.0`) e `Dockerfile` (`fonts-font-awesome` no `apt-get install`).

**Interfaces produzidas:**
- `ICONS: dict[str, int]`: microphone f130, lightbulb f0eb, check f00c, star f005, heart f004, clock f017, chart f080, money f0d6, rocket f135, users f0c0, phone f10b, warning f071, question f128, target f140, book f02d, globe f0ac, gear f013, chat f075, play f04b, home f015.
- `normalize_scenes(scenes: list[dict], duration: float) -> list[dict]`: entrada com `start`, `title`, `icon`; saída com `start`, `end`, `title`, `icon`.
- `caption_groups(transcript: dict) -> list[dict]`: cada grupo tem `start`, `end` e `words` (itens originais do transcript).
- `fit_text(text: str, size: int, max_width: int, max_lines: int = 2) -> tuple[ImageFont.FreeTypeFont, list[str]]`

- [ ] **Passo 1: escrever os testes que falham**

```python
def scene(start, title="A"):
    return {"start": start, "title": title, "icon": "star"}

def transcript(*words):
    return {"segments": [{"words": [{"word": w, "start": s, "end": e} for w, s, e in words]}]}

def test_scenes_cover_whole_audio():
    result = normalize_scenes([scene(6, "B"), scene(1, "A"), scene(6.5, "C"), scene(40, "D")], 10)
    assert [(s["title"], s["start"], s["end"]) for s in result] == [("A", 0.0, 6), ("B", 6, 10)]

def test_scenes_all_after_end_keep_first():
    assert [(s["start"], s["end"]) for s in normalize_scenes([scene(40), scene(50)], 10)] == [(0.0, 10)]

def test_captions_break_on_size_punctuation_and_pause():
    groups = caption_groups(transcript(
        ("a", 0, .2), ("b", .2, .4), ("c", .4, .6), ("d", .6, .8), ("e", .8, 1), ("fim.", 1, 1.2),
        ("g", 1.3, 1.5), ("h", 4, 4.2)))
    assert [[w["word"] for w in g["words"]] for g in groups] == [["a", "b", "c", "d"], ["e", "fim."], ["g"], ["h"]]
    assert groups[0]["end"] == .8            # emenda com o grupo seguinte
    assert groups[2]["end"] == pytest.approx(1.8)  # pausa longa: some 0,3 s depois da fala

@pytest.mark.parametrize("text", ["Sua voz no vídeo", "Um título bem mais longo do que o esperado para a cena", "Anticonstitucionalissimamente"])
def test_text_always_fits(text):
    font, lines = fit_text(text, 104, 908)
    assert len(lines) <= 2 and all(font.getlength(line) <= 908 for line in lines)
    assert " ".join(lines) == text

def test_every_icon_exists_in_font():
    font = ImageFont.truetype(ICON_FONT, 300)
    missing = bytes(font.getmask("\ueeee"))
    assert all(bytes(font.getmask(chr(code))) != missing for code in ICONS.values())
```

- [ ] **Passo 2:** rodar e confirmar a falha por módulo inexistente.
- [ ] **Passo 3: implementar as quatro interfaces**
  - `normalize_scenes`: ordenar por `start`; descartar as que começam em `duration` ou depois, mantendo ao menos a primeira; descartar a que começa menos de 1,5 s depois da anterior mantida; a primeira começa em 0.0; `end` é o início da próxima ou `duration`.
  - `caption_groups`: fechar o grupo com 4 palavras, com palavra terminada em `.`, `!`, `?` ou `…`, ou com pausa maior que 0,6 s. `end` é o menor valor entre o fim da última palavra + 0,3 s e o início do próximo grupo.
  - `fit_text`: quebra gulosa por palavras; reduzir a fonte de 4 em 4 px até caber em largura e linhas.
  - Constantes: `TEXT_FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"` e `ICON_FONT = "/usr/share/fonts/opentype/font-awesome/FontAwesome.otf"`.
- [ ] **Passo 4:** rodar a suíte. Esperado: tudo passa.

### Tarefa 2: Desenho e render

**Arquivos:** alterar `scripts/python_render_tools.py` e `tests/test_python_render.py`.

**Interfaces**
- Consome: tudo da Tarefa 1 e `validate_safe_path` de `scripts/ffmpeg_tools.py`.
- Produz:
  - `render_frame(t: float, scenes: list[dict], groups: list[dict], background: Image.Image) -> Image.Image`
  - `render_scenes_impl(storyboard_json: str, transcript_json: str, output_mp4: str, duration: float, allowed_root: str = ".", log_path: str | None = None) -> str`
  - `@tool("render_scenes")` com os mesmos parâmetros, que só delega.
  - `storyboard_json` contém `{"scenes": [{"start", "title", "icon"}]}`.

- [ ] **Passo 1: escrever os testes que falham**

```python
def test_frame_moves_and_changes_scene():
    background = make_background()
    scenes = normalize_scenes([scene(0, "Um"), scene(5, "Dois")], 10)
    a, b, c = (render_frame(t, scenes, [], background) for t in (2, 3, 7))
    assert a.size == (1080, 1920)
    empty = (0, 1500, 1080, 1920)            # área sem texto: só o fundo se move
    assert ImageChops.difference(a.crop(empty), b.crop(empty)).getbbox()
    title = (86, 760, 994, 1100)
    assert ImageChops.difference(a.crop(title), c.crop(title)).getbbox()

def test_background_contrast():
    # luminância relativa WCAG do pixel mais claro do fundo contra o destaque #38BDF8
    assert contrast((0x38, 0xBD, 0xF8), brightest_pixel(make_background())) >= 4.5

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="requer ffmpeg")
def test_render_writes_vertical_video(tmp_path):
    # grava s.json (2 cenas) e t.json (3 palavras) em tmp_path
    out = render_scenes_impl(str(tmp_path / "s.json"), str(tmp_path / "t.json"), str(tmp_path / "o.mp4"), 2.0, str(tmp_path))
    info = inspect_media_impl(out, str(tmp_path))
    assert (info["width"], info["height"], info["fps"]) == (1080, 1920, 30)
    assert info["duration"] == pytest.approx(2, abs=0.1)

def test_ffmpeg_failure_is_reported(tmp_path):
    # mesmos JSONs; o.mp4 é uma pasta existente, então o FFmpeg não consegue gravar
    with pytest.raises(RuntimeError, match="Falha ao executar ffmpeg"):
        render_scenes_impl(..., str(tmp_path / "o.mp4"), 2.0, str(tmp_path))
```

`contrast` e `brightest_pixel` são funções auxiliares do próprio teste.

- [ ] **Passo 2:** rodar e confirmar a falha.
- [ ] **Passo 3: implementar**
  - `make_background() -> Image.Image`: imagem 1280x2120 criada uma vez, base `#0F172A` com duas elipses desfocadas (`#0C3F5C` e `#1E3A8A`). Cada quadro recorta 1080x1920 com deslocamento `100 + 100*sin(t/3)` em x e `100 + 100*cos(t/4)` em y.
  - Cena: ícone de 300 px na cor de destaque, centro em (540, 560), com oscilação vertical de 12 px; título centralizado em (540, 900), largura máxima 908.
  - Entrada em 0,4 s com suavização (`1 - (1 - p)**3`), subindo 60 px, e saída em 0,3 s; ambas com opacidade, em camada RGBA. A última cena não tem saída.
  - Legenda: `fit_text(..., 92, 908)`, base em y = 1420, palavra falada em `#38BDF8` e as demais em `#F8FAFC`, sem animação de entrada.
  - Render: `subprocess.Popen` do `ffmpeg` com `rawvideo rgb24` por stdin, `libx264 -preset veryfast -crf 18 -pix_fmt yuv420p`, `round(duration * 30)` quadros e stderr em arquivo temporário (evita bloqueio do pipe). Tratar `BrokenPipeError`, usar `wait(timeout=60)`, encerrar o processo em qualquer exceção, registrar em `log_path` e lançar `RuntimeError` no mesmo formato de `_run_media_cmd`.
- [ ] **Passo 4:** rodar a suíte. Esperado: tudo passa.
- [ ] **Passo 5:** gerar um vídeo com `jobs/6391d468/intermediate/transcript.json` e cenas escritas à mão, sem LLM. Extrair 10 quadros e conferir visualmente: textos inteiros, ícones corretos, legenda na posição pedida.

### Tarefa 3: Ligação no grafo e documentação

**Arquivos:** alterar `agent_graph.py`, `tests/test_pipeline.py`, `config/DESIGN.md` e `CLAUDE.md`.

**Interfaces**
- Consome: `ICONS`, `render_scenes`.
- Produz:
  - `class Scene(BaseModel)`: `start: float`, `title: str`, `icon: Literal[*ICONS]`
  - `class ScenePlan(BaseModel)`: `scenes: list[Scene]`, com `min_length=1`
  - `plan_scenes_node(state) -> dict`: grava `intermediate/storyboard.json` e retorna `storyboard_path`
  - `route_after_transcribe(state) -> Literal["storyboard", "plan_scenes"]`

- [ ] **Passo 1: escrever os testes que falham**
  - `test_route_after_transcribe`: `has_video` verdadeiro leva a `"storyboard"`; falso, a `"plan_scenes"`.
  - `test_plan_scenes_writes_storyboard`: com `FakeLLM`, `storyboard.json` contém as cenas e houve exatamente uma chamada.
  - `test_plan_scenes_rejects_silence`: transcript sem palavras gera `ValueError` com "Nenhuma fala reconhecida", e o `FakeLLM` não é chamado.
  - `test_render_audio_only`: com FFmpeg real, `sine` de 2 s como `audio_clean_path` e `has_video=False`, a saída tem vídeo 1080x1920 e áudio.
- [ ] **Passo 2:** rodar e confirmar a falha.
- [ ] **Passo 3: implementar**
  - Arestas: `transcribe` → condicional → `storyboard` ou `plan_scenes`; `plan_scenes` → `render`.
  - Prompt de `plan_scenes`: cenas de 4 a 7 s, a primeira em 0; `start` igual ao início de uma palavra do transcript; título de 2 a 5 palavras em português, que resuma a ideia sem repetir a legenda; ícone ligado ao sentido da fala; não inventar fatos. Enviar o transcript e a duração.
  - `render_node`: `render_scenes` quando não há vídeo, `hyperframes_render` quando há. A voz e a trilha seguem como estão.
  - Remover os ramos só de áudio que ficam sem uso em `_composition_template`, `storyboard_node` e `validate_node`.
  - `DESIGN.md`: retirar as menções a entrada só de áudio e avisar que esse visual fica em `scripts/python_render_tools.py`.
  - `CLAUDE.md`: atualizar mapa de arquivos, fluxo de dados e stack.
- [ ] **Passo 4:** rodar a suíte completa e `uvx ruff check .`. Esperado: tudo passa e no máximo 29 avisos, a contagem atual.

### Tarefa 4: Execução real com a gravação de teste

Exige autorização do usuário: uma chamada à API da OpenAI.

- [ ] **Passo 1:** rodar o ClipScript com a gravação de teste do usuário e `WHISPER_MODEL=small`.
- [ ] **Passo 2:** conferir 10 quadros, duração (31,8 s ± 0,2), 1080x1920 e volume da voz.
- [ ] **Passo 3:** entregar o caminho do vídeo para o usuário assistir com som. Ajustes de estilo entram aqui, antes do vídeo final.

### Tarefa 5: Vídeo final

Depende do usuário em dois pontos. Não usa código novo.

- [ ] **Passo 1 (usuário):** enviar o link do tema.
- [ ] **Passo 2:** identificar só o tema e escrever um roteiro original de 70 a 75 palavras, sem copiar frases do material do link.
- [ ] **Passo 3 (usuário):** aprovar o roteiro e gravar.
- [ ] **Passo 4:** com autorização, rodar como na Tarefa 4 e comparar a transcrição com o roteiro. Se houver palavra errada na legenda, repetir com `WHISPER_MODEL=medium`.

## Fora do escopo

Clonagem de voz, trilha sonora, imagens geradas por IA e novo visual para entradas com vídeo.

import pytest

from app.services.week_scripts import read_scripts, speech_text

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


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Custa R$ 50.", "Custa cinquenta reais."),
        ("Custa R$ 1.", "Custa um real."),
        ("São 50 % do time.", "São cinquenta por cento do time."),
        ("São 2 milhões em 2 dias.", "São dois milhões em dois dias."),
        ("Custa R$ 2,50.", "Custa dois reais e cinquenta centavos."),
        ("São 1.500 pedidos.", "São mil e quinhentos pedidos."),
        ("Cresceu 3,5%.", "Cresceu três vírgula cinco por cento."),
        ("Sem ponto final", "Sem ponto final."),
        ("“Aspas” e 'aspas'!", "Aspas e aspas!"),
        ("Copo d'água.", "Copo d'água."),
        ("Leia https://exemplo.com agora.\nFim.", "Fim."),
        ("**Negrito** e `código`.", "Negrito e código."),
        ("Um guarda-chuva.", "Um guarda-chuva."),
        ("IA — sem susto.", "IA, sem susto."),
        ("CTA (final): chama na DM", "chama na DM."),
        ("🎬 Fala: Oi.\nTchau.", "Oi. Tchau."),
    ],
)
def test_speech_text(written, spoken):
    assert speech_text(written) == spoken


@pytest.mark.parametrize("written", ["24/7", "GPT-4", "14h30", "1º", "R$ 2", "US$ 50", "US$", "%"])
def test_unreadable_number(written):
    [script] = read_scripts(f"1) Título\nAtende {written} milhões.")
    assert script.problem == f"Escreva por extenso: {written}"


def test_limits():
    empty, limit, long = read_scripts(f"1) A\n🔗 Link: x\n2) B\n{'oi ' * 300}\n3) C\n{'oi ' * 301}")
    assert empty.problem == "Este roteiro não tem fala."
    assert limit.problem is None
    assert "passa de 300 palavras" in long.problem


def test_same_text_twice():
    first, second = read_scripts("1) A\nOi.\n2) A\nOi.")
    assert first.key != second.key


@pytest.mark.parametrize("content", ["", "Só um texto.\n\n- item"])
def test_no_scripts(content):
    assert read_scripts(content) == []


def test_inner_list_is_not_a_script():
    first, second = read_scripts("1) A\nOi.\n2) B\nFaça assim:\n1) Abra.\n5) Feche.")
    assert (first.title, second.title) == ("A", "B")


def test_windows_file():
    [script] = read_scripts("\ufeff1) Título\r\nOi, tudo bem?\r\n")
    assert (script.title, script.text) == ("Título", "Oi, tudo bem?")


@pytest.mark.parametrize("written", ["2 tarefas", "200 opções", "1 vez", "2 vezes", "2 mulheres", "2 mãos", "2 viagens"])
def test_feminine_number_is_left_to_the_author(written):
    # "dois tarefas" seria falado errado.
    [script] = read_scripts(f"1) Título\nFaltam {written}.")
    assert script.problem == f"Escreva por extenso: {written.split()[0]}"


def script_with(labels, *parts):
    return "1) Título\n" + "\n".join(f"{label} {part}" for label, part in zip(labels, parts, strict=True))


PARTS = ("E se sobrasse tempo?", "Mostre uma mesa cheia.", "Chama na DM.")


@pytest.mark.parametrize(
    "labels",
    [
        ("- Gancho:", "- Desenvolvimento:", "- CTA:"),
        ("**Gancho (0-3s):**", "**Desenvolvimento:**", "**CTA:**"),
        ("Gancho:", "Desenvolvimento (30s):", "cta:"),
        ("🎬 Roteiro:\nGancho:", "Desenvolvimento:\n-", "CTA:\n"),
    ],
)
def test_parts_follow_the_labels(labels):
    [script] = read_scripts(script_with(labels, *PARTS))
    assert (script.parts.hook, script.parts.development, script.parts.cta) == PARTS
    assert script.text == " ".join(PARTS)
    assert "parts" not in script.model_dump()


@pytest.mark.parametrize(
    "content",
    [
        "1) T\nGancho: Oi.\nDesenvolvimento: Mostre.",
        "1) T\nCTA: Oi.\nDesenvolvimento: Mostre.\nGancho: Vem.",
        "1) T\nFala solta.\nGancho: Oi.\nDesenvolvimento: Mostre.\nCTA: Vem.",
        "1) T\nGancho: Oi.\nDesenvolvimento:\nCTA: Vem.",
    ],
)
def test_script_without_the_three_labels_has_no_parts(content):
    [script] = read_scripts(content)
    assert script.parts is None and script.text and "Gancho" not in script.text


@pytest.mark.parametrize(
    "labels",
    [
        ("### Gancho\n", "### Desenvolvimento\n", "### CTA\n"),
        ("Gancho - ", "Desenvolvimento - ", "CTA final: "),
        ("> Gancho: ", "🎯 Desenvolvimento: ", "Chamada para ação: "),
        ("**Gancho (0-3s):** ", "**Desenvolvimento:** ", "**CTA:** "),
    ],
)
def test_other_ways_to_write_the_labels(labels):
    texts = ("Oi.", "Mostre a mesa.", "Vem.")
    [script] = read_scripts("1) A\n" + "\n".join(map("".join, zip(labels, texts, strict=True))))
    assert script.problem is None and script.text == "Oi. Mostre a mesa. Vem."
    assert (script.parts.hook, script.parts.development, script.parts.cta) == texts


@pytest.mark.parametrize("cta", ["CTA de fechamento: Vem.", "Vem."])
def test_incomplete_labels_are_not_narrated(cta):
    [script] = read_scripts(f"1) A\nGancho: Oi.\nDesenvolvimento: Mostre a mesa.\n{cta}")
    assert "Gancho:, Desenvolvimento: e CTA:" in script.problem


def test_label_words_inside_the_speech_are_fine():
    [script] = read_scripts("1) A\nDesenvolvimento pessoal começa cedo.\nO gancho: uma boa pergunta.")
    assert script.problem is None and script.parts is None


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("Escolha a opção A - rápida", "Escolha a opção A, rápida."),
        ("O bom gancho: uma pergunta", "O bom gancho: uma pergunta."),
    ],
)
def test_marks_in_the_middle_of_a_line_stay(written, spoken):
    assert speech_text(written) == spoken

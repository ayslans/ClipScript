"""Separa o arquivo semanal em roteiros e prepara o texto exato que a voz vai falar."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from decimal import Decimal

from num2words import num2words
from pydantic import BaseModel, Field

from app.agent.schemas import SpeechParts

MAX_WORDS = 300

HEADING = re.compile(r"(\d+)\)\s+(.+)")
NOT_SPOKEN = re.compile(r"\s*[🔗📊💡]|.*https?://")
BULLET = re.compile(r"^\s*(?:[-•]|\d+[.)])\s+")
# "Gancho:", "Gancho (0-3s):", "Gancho - " ou só "Gancho" na linha, mesmo depois de emoji ou ">".
LABEL = re.compile(
    r"^\W*(gancho|desenvolvimento|cta(?:\s+final)?|chamada\s+para\s+(?:a\s+)?ação)\s*(?:\([^)]*\))?\s*(?::\s*|\s[-–—]\s+|$)",
    re.IGNORECASE,
)
# Parece rótulo, mas não um dos aceitos: "CTA de fechamento:".
NEAR_LABEL = re.compile(r"\W*(?:gancho|desenvolvimento|cta|chamada)\b[^:]{0,30}:", re.IGNORECASE)
# Aspas simples dentro da palavra ("d'água") ficam.
QUOTES = re.compile(r"[“”\"«»`*#]|(?<!\w)['‘’]|['‘’](?!\w)")
NUMBER = re.compile(r"(?<![\w/:.,$-])(?<!\$\s)(R\$\s*)?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(\s?%)?(?![\w/:-]|[.,]\d)")
MASCULINE = re.compile(r"\b(?:um|dois|\w+entos)\b")
# shortcut: terminações e palavras comuns, sem dicionário; amplie se a voz errar o gênero de outra palavra.
FEMININE_NEXT = re.compile(
    r"\s+(?!(?:dias?|\w*emas?|\w*ilhões)\b)"
    r"(?:\w*(?:as?|ões|ades?|vez|vezes|agens?|gens)"
    r"|mulher(?:es)?|mãos?|(?:noite|parte|fase|frase|rede|chave|base|classe|crise|análise)s?)\b",
    re.IGNORECASE,
)
SCALE_NEXT = re.compile(r"\s+(?:mil|\w*ilh(?:ão|ões))\b", re.IGNORECASE)
UNREAD = re.compile(r"(?:\S*\$\s*)?\S*\d\S*|\S*[$%]\S*")


class WeekScript(BaseModel):
    key: str
    title: str
    text: str
    problem: str | None = None
    # Só com Gancho, Desenvolvimento e CTA; não vai para a página.
    parts: SpeechParts | None = Field(default=None, exclude=True)


def _spell(match: re.Match[str]) -> str:
    currency, whole, cents, percent = match.groups()
    value = Decimal(whole.replace(".", "") + (f".{cents}" if cents else ""))
    if currency:
        # "R$ 2 milhões" viraria "dois reais milhões".
        if SCALE_NEXT.match(match.string, match.end()):
            return match[0]
        return num2words(value, lang="pt_BR", to="currency")
    words = num2words(value, lang="pt_BR")
    if percent:
        return f"{words} por cento"
    # Sem saber o gênero, "2 tarefas" viraria "dois tarefas"; anos não concordam com a palavra seguinte.
    is_year = "." not in whole and 1900 <= value < 2100
    ambiguous = MASCULINE.search(words) and FEMININE_NEXT.match(match.string, match.end())
    return match[0] if ambiguous and not is_year else words


def _script_lines(block: str) -> list[str]:
    """Com a claquete, a fala começa depois dela."""
    lines = block.splitlines()
    start = next((index for index, line in enumerate(lines) if line.lstrip().startswith("🎬")), None)
    return lines if start is None else [lines[start].partition(":")[2], *lines[start + 1 :]]


def speech_text(block: str) -> str:
    lines = _script_lines(block)

    spoken = []
    for line in lines:
        if NOT_SPOKEN.match(line):
            continue
        line = QUOTES.sub("", BULLET.sub("", line, count=1))
        line = re.sub(r"\[[^\]]*\]", " ", LABEL.sub("", line, count=1))
        line = "".join(char for char in line if unicodedata.category(char) != "So" and char not in "\ufe0f\u200d")
        line = " ".join(re.sub(r"\s+[—–-]\s+", ", ", line).split())
        if re.search(r"\w", line):
            spoken.append(line if line[-1] in ".!?…:;," else f"{line}.")
    return NUMBER.sub(_spell, " ".join(spoken))


def _speech_parts(block: str, text: str) -> SpeechParts | None:
    parts: list[tuple[str, list[str]]] = [("", [])]
    for line in _script_lines(block):
        label = LABEL.match(QUOTES.sub("", BULLET.sub("", line, count=1)))
        if label:
            name = label[1].casefold()
            parts.append((name if name in ("gancho", "desenvolvimento") else "cta", []))
        parts[-1][1].append(line)
    if [name for name, _ in parts] != ["", "gancho", "desenvolvimento", "cta"]:
        return None
    before, *spoken = (speech_text("\n".join(lines)) for _, lines in parts)
    if before or not all(spoken) or " ".join(spoken) != text:
        return None
    return SpeechParts(hook=spoken[0], development=spoken[1], cta=spoken[2])


def _has_label(block: str) -> bool:
    lines = (QUOTES.sub("", BULLET.sub("", line, count=1)) for line in _script_lines(block))
    return any(LABEL.match(line) or NEAR_LABEL.match(line) for line in lines)


def _problem(text: str) -> str | None:
    if not text:
        return "Este roteiro não tem fala."
    if len(text.split()) > MAX_WORDS:
        return f"Este roteiro passa de {MAX_WORDS} palavras."
    unread = UNREAD.search(text)
    return f"Escreva por extenso: {unread[0].strip('.,;:!?()')}" if unread else None


def read_scripts(content: str) -> list[WeekScript]:
    """Cada roteiro começa em "N) Título", em sequência, e termina no próximo ou em uma linha "---"."""
    blocks: list[tuple[str, list[str]]] = []
    is_open = False
    for line in content.lstrip("\ufeff").splitlines():
        heading = HEADING.fullmatch(line.strip())
        if heading and int(heading[1]) == len(blocks) + 1:
            blocks.append((heading[2].strip(), []))
            is_open = True
        elif re.fullmatch(r"-{3,}", line.strip()):
            is_open = False
        elif is_open:
            blocks[-1][1].append(line)

    scripts = []
    for number, (title, lines) in enumerate(blocks):
        block = "\n".join(lines)
        text = speech_text(block)
        key = hashlib.sha256(f"{number}\n{title}\n{text}".encode()).hexdigest()[:12]
        parts = _speech_parts(block, text)
        problem = _problem(text)
        # Sem as três partes, uma orientação de produção seria lida em voz alta.
        if not problem and not parts and _has_label(block):
            problem = "Use os três rótulos, nesta ordem: Gancho:, Desenvolvimento: e CTA:."
        scripts.append(WeekScript(key=key, title=title, text=text, problem=problem, parts=parts))
    return scripts

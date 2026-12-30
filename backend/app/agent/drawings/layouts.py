"""Os desenhos das cenas e o vocabulário que a IA pode usar."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.drawings.pieces import (
    BLUE,
    GREEN,
    ORANGE,
    PURPLE,
    WHITE,
    YELLOW,
    burst,
    city,
    clock,
    confetti,
    cursor,
    desk,
    floor,
    group,
    laptop,
    panel,
    particles,
    person,
    pile,
    preview,
    ring,
    robot,
    shadow,
    sheet,
    sparks,
    title,
)


class SceneChoice(BaseModel):
    """O que a IA escolhe para um trecho da fala."""

    index: int = Field(description="Número do trecho da fala.")
    layout: str = Field(description="Nome do desenho.")
    title_top: str = Field(description="Primeira linha do título, em maiúsculas, com até 18 caracteres.")
    title_bottom: str = Field(description="Segunda linha, maior, em maiúsculas, com até 14 caracteres.")
    labels: list[str] = Field(description="Textos curtos do desenho, com até 24 caracteres cada.")
    color: Literal["roxo", "laranja", "azul"]
    cast: list[Literal["cacheado", "longo", "curto"]] = Field(description="Uma pessoa por lugar do desenho.")


@dataclass(frozen=True)
class Motion:
    """Tempos em segundos: do início da cena no desenho, do início do vídeo na composição."""

    kind: str
    target: str
    at: float
    duration: float
    options: dict[str, float | str]


@dataclass(frozen=True)
class Drawing:
    background: str
    middle: str
    front: str
    title: str
    motions: list[Motion]


@dataclass(frozen=True)
class Layout:
    description: str
    labels: int
    people: int
    draw: Callable[[SceneChoice, str, float], Drawing]


@dataclass(frozen=True)
class Palette:
    main: str
    dark: str
    floor: str
    bits: tuple[str, ...]


COLORS = {
    "roxo": Palette(PURPLE, "#5B3FE0", "#2A1D6B", ("#B9A8FF", YELLOW, WHITE)),
    "laranja": Palette(ORANGE, "#F2551E", "#B8360C", (YELLOW, WHITE, "#FFB08F")),
    "azul": Palette(BLUE, "#1F54DB", "#0E2F8F", ("#8FB2FF", YELLOW, WHITE)),
}
NOMINAL = 3  # os desenhos marcam os tempos para uma cena de 3 s


class Stage:
    """Reúne os movimentos de uma cena e os ajusta à duração dela."""

    def __init__(self, choice: SceneChoice, prefix: str, seconds: float) -> None:
        self.choice, self.prefix, self.seconds = choice, prefix, seconds
        self.palette = COLORS[choice.color]
        self.motions: list[Motion] = []

    def id(self, name: str) -> str:
        return f"{self.prefix}-{name}"

    def move(self, kind: str, target: str, at: float, duration: float | None = None, **options: Any) -> None:
        """Alvo: nome no desenho, com ou sem ".parte"; sem duração, o movimento vai até o fim da cena."""
        start = round(at * self.seconds / NOMINAL, 3)
        rest = self.seconds - start
        size = rest if duration is None else min(duration * min(self.seconds / NOMINAL, 1), rest)
        self.motions.append(Motion(kind, f"#{self.id(target)}", start, round(size, 3), options))

    def scene(self, kind: str, at: float, duration: float, **options: Any) -> None:
        """Movimento da cena inteira: câmera ou tremor."""
        self.move(kind, "", at, duration, **options)
        self.motions[-1] = Motion(kind, f"#{self.prefix}", *_times(self.motions[-1]), options)

    def impact(self, at: float, *names: str, force: float = 18) -> None:
        self.scene("shake", at, 0.225, force=force)
        for name in names:
            self.move("sparks" if name.startswith("spark") else "ring", name, at, 0.6)

    def person(self, name: str, x: float, y: float, scale: float, seat: int, **options: Any) -> str:
        figure = person(self.id(name), self.choice.cast[seat], **options)
        return shadow(x, y + 262 * scale, int(175 * scale)) + group(figure, x, y, scale, self.id(f"{name}-body"))

    def finish(self, middle: str, front: str, slam: float = 0.75, background: str = "") -> Drawing:
        """Fundo, título e câmera comuns a todos os desenhos."""
        palette = self.palette
        backdrop = burst(self.id("rays"), palette.main, palette.dark) + background
        self.move("spin", "rays", 0)
        self.move("bob", "rays-halo", 0, y=0, rotation=0.1, beat=0.5)
        self.move("particles", "bits", 0)
        self.move("letters_fall", "top", 0.05, 0.85)
        self.move("letters_slam", "bottom", slam, 0.62)
        self.scene("camera", 0.2, 1.1, zoom=1.1)
        self.scene("camera", 1.4, 0.35, zoom=1.0, ease="expo.out")
        self.scene("camera", 1.8, 1.1, zoom=1.09, y=-24)
        heading = title(self.id("top"), self.choice.title_top, 395, 122, WHITE)
        heading += title(self.id("bottom"), self.choice.title_bottom, 580, 186, YELLOW)
        return Drawing(backdrop + particles(self.id("bits"), palette.bits), middle, front, heading, self.motions)


def _times(motion: Motion) -> tuple[float, float]:
    return motion.at, motion.duration


def draw_doubt(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    window = f'<g transform="translate(0 130)">{city(stage.id("city"))}</g>'
    middle = group(robot(stage.id("robot")), 800, 1010, 1.04, stage.id("robot-body"))
    middle += ring(stage.id("ring"), 800, 1260, YELLOW, 210)
    front = stage.person("ana", 320, 985, 1.18, 0, mouth="worried")
    front += f'<g transform="translate(0 130)">{desk()}</g>'
    front += group(laptop(), 330, 1272, 1.05, stage.id("laptop"))
    front += group(pile(stage.id("pile-a"), 11), 85, 1272, 0.9) + group(pile(stage.id("pile-b"), 8), 575, 1272, 0.85)
    stage.move("slide", "pile-a .paper", 0.1, 0.6, from_y=-900, ease="bounce.out", stagger=0.025)
    stage.move("slide", "pile-b .paper", 0.1, 0.55, from_y=-900, ease="bounce.out", stagger=0.025)
    stage.move("slide", "robot-body", 0.5, 0.3, from_y=-1300, ease="power3.in")
    stage.impact(0.8, "ring", force=20)
    stage.move("bob", "robot .head", 1.0, y=-8, rotation=4, beat=0.3)
    stage.move("wave", "robot .arm-right", 1.2, 1.4, x=120, angle=30)
    stage.move("slide", "ana .pupil", 0.86, 0.1, to_x=9)
    stage.move("blink", "ana .eyes", 1.3, 0.12)
    stage.move("bob", "laptop", 0.1, 2.0, y=0, rotation=1.5, beat=0.08)
    # A faixa risca o título, que despenca, e a pessoa relaxa.
    strike = (
        f'<path id="{stage.id("strike")}" d="M-500 26 L500 -26" stroke="{ORANGE}" stroke-width="38" fill="none" '
        'stroke-linecap="round" stroke-dasharray="1010" stroke-dashoffset="1010" opacity="0"/>'
    )
    stage.move("draw", "strike", 2.2, 0.14, length=1010, ease="power4.in")
    stage.impact(2.34, "spark", force=24)
    stage.move("letters_drop", "bottom", 2.42, 0.55)
    stage.move("fade", "ana .mouth-worried", 2.35, 0.02, **{"from": 1, "to": 0})
    stage.move("fade", "ana .mouth-smile", 2.35, 0.02)
    drawing = stage.finish(middle, front, slam=1.1, background=window)
    extra = group(strike, 540, 510) + sparks(stage.id("spark"), 540, 510, 16)
    return Drawing(drawing.background, drawing.middle, drawing.front, drawing.title + extra, drawing.motions)


def draw_time(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    arc = (
        f'<circle id="{stage.id("arc")}" r="318" fill="none" stroke="{YELLOW}" stroke-width="42" opacity="0" '
        'stroke-linecap="round" stroke-dasharray="1998" stroke-dashoffset="1998" transform="rotate(-90) scale(1 -1)"/>'
    )
    middle = ring(stage.id("ring"), 540, 930, YELLOW, 330)
    middle += group(arc + clock(stage.id("clock")), 540, 930, 1.05, stage.id("clock-body"))
    middle += sparks(stage.id("spark"), 540, 930, 18)
    front = stage.person("left", 205, 1130, 0.95, 0, arm=True) + stage.person("right", 860, 1130, 0.95, 1, arm=True)
    front += stage.person("center", 540, 1165, 1.08, 2) + floor(stage.palette.floor, 1420)
    stage.move("slide", "clock-body", 0.05, 0.7, from_scale=0.2, from_rotation=-220)
    stage.move("spin", "clock-minute", 0.2, 1.7, to=-1800, ease="power3.inOut")
    stage.move("spin", "clock-hour", 0.2, 1.7, **{"from": 60, "to": -90}, ease="power3.inOut")
    stage.move("draw", "arc", 0.2, 1.3, length=1998)
    stage.impact(1.32, "ring", "spark", force=22)
    for name, at in (("left", 1.5), ("right", 1.62), ("center", 1.76)):
        stage.move("jump", f"{name}-body", at, 0.93, height=800)
    stage.move("wave", "left .arm", 2.3, 0.7)
    stage.move("wave", "right .arm", 2.35, 0.65)
    stage.move("blink", "center .eyes", 2.75, 0.12)
    return stage.finish(middle, front)


def draw_agent(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle = group(panel(stage.id("panel"), choice.labels), 700, 985, 1.08, stage.id("panel-body"))
    front = shadow(215, 1378, 180) + group(robot(stage.id("robot")), 215, 1080, 0.94, stage.id("robot-body"))
    front += "".join(group(sheet(), 540, 940, 0.9, stage.id(f"sheet{i}")) for i in range(5))
    for index, y in enumerate((881, 1009, 1136)):
        front += ring(stage.id(f"ring{index}"), 488, y, GREEN, 46)
        front += sparks(stage.id(f"spark{index}"), 488, y, 8, (YELLOW, GREEN))
    front += floor(stage.palette.floor, 1400)
    stage.move("slide", "panel-body", 0.1, 0.65, from_x=900, from_rotation=26, from_scale=0.7)
    stage.move("jump", "robot-body", 0.15, 0.93)
    stage.move("wave", "robot .arm-right", 0.9, x=120, angle=34, beat=0.17)
    stage.move("wave", "robot .arm-left", 0.9, x=-120, angle=-26, beat=0.21)
    stage.move("bob", "robot .head", 1.1, y=-9, rotation=4, beat=0.26)
    for index in range(5):
        at = 0.55 + index * 0.38
        flight = {"from_x": -900, "from_y": 260 - index * 130, "from_rotation": -80 + index * 30, "to_x": 150}
        stage.move("slide", f"sheet{index}", at, 0.5, **flight, to_scale=0.1, to_rotation=190, ease="power1.inOut")
        stage.move("fade", f"sheet{index}", at + 0.5, 0.04, **{"from": 1, "to": 0})
    for index, at in enumerate((0.95, 1.5, 2.1)):
        stage.move("slide", f"panel-row{index}", at - 0.1, 0.28, from_x=60, from_scale=0.2, ease="back.out(1.6)")
        stage.move("fade", f"panel-row{index}", at - 0.1, 0.1)
        stage.move("pop", f"panel-check{index}", at + 0.14, 0.5)
        stage.impact(at + 0.16, f"ring{index}", f"spark{index}", force=9)
    return stage.finish(middle, front, slam=0.4)


def draw_decision(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle = group(preview(stage.id("card"), choice.labels[0]), 710, 985, 1.06, stage.id("card-body"))
    middle += ring(stage.id("ring"), 700, 1165, YELLOW, 260) + sparks(stage.id("spark"), 700, 1165, 20)
    front = stage.person("boss", 262, 1050, 1.2, 0, arm=True) + floor(stage.palette.floor)
    front += group(cursor(), 760, 1175, 1.15, stage.id("cursor")) + confetti(stage.id("paper"), 700, 1150)
    stage.move("slide", "card-body", 0.05, 0.6, from_x=760, from_y=200, from_rotation=40, from_scale=0.6)
    stage.move("jump", "boss-body", 0.1, 0.93, height=900)
    stage.move("grow", "card-body .bar", 0.45, 0.75, stagger=0.06)
    stage.move("slide", "cursor", 0.9, 0.55, from_x=420, from_y=620)
    stage.move("fade", "cursor", 0.9, 0.05)
    stage.move("slide", "card-button", 1.55, 0.35, from_scale=0.78, ease="elastic.out(1.3,.35)")
    stage.impact(1.62, "ring", "spark", force=26)
    stage.move("confetti", "paper", 1.62, 1.3)
    stage.move("wave", "boss .arm", 1.7, 1.2, beat=0.13)
    stage.move("blink", "boss .eyes", 0.95, 0.12)
    return stage.finish(middle, front, slam=0.6)


LAYOUTS: dict[str, Layout] = {
    "duvida": Layout(
        "Pessoa tensa na mesa com pilhas de papel, um robô chega, a segunda linha do título é riscada e cai, e ela "
        "sorri. Use para medo, mito ou dúvida que a fala desfaz: o título traz o medo.",
        0,
        1,
        draw_doubt,
    ),
    "tempo": Layout(
        "Relógio gira para trás e três pessoas saltam felizes. Use para ganho de tempo, agilidade e equipe.",
        0,
        3,
        draw_time,
    ),
    "agente": Layout(
        "Robô recebe papéis e marca três itens em um painel. Use para o que a IA faz; os textos são três ações curtas.",
        3,
        0,
        draw_agent,
    ),
    "decisao": Layout(
        "Pessoa confere uma prévia e clica em um botão, com confete. Use para decisão humana, aprovação ou resultado; "
        "o texto é o botão, com uma palavra.",
        1,
        1,
        draw_decision,
    ),
}

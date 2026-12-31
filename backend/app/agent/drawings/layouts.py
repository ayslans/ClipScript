"""Os desenhos das cenas e o vocabulário que a IA pode usar."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.drawings.pieces import (
    BLUE,
    GREEN,
    NAVY,
    ORANGE,
    PURPLE,
    WHITE,
    YELLOW,
    S,
    block,
    bubble,
    burst,
    calendar,
    card,
    city,
    clock,
    confetti,
    cursor,
    desk,
    floor,
    group,
    laptop,
    magnifier,
    message,
    panel,
    particles,
    person,
    phone,
    pile,
    preview,
    ring,
    robot,
    shadow,
    sheet,
    side_split,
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
        if kind == "jump":  # sem quem pule, a sombra ficaria sozinha no chão
            self.move("fade", target.replace("-body", "-shadow"), at + 0.08, 0.2)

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
        return self.shadow(name, x, y + 262 * scale, int(175 * scale)) + group(figure, x, y, scale, self.id(f"{name}-body"))

    def shadow(self, name: str, x: float, y: float, width: int) -> str:
        return f'<g id="{self.id(f"{name}-shadow")}">{shadow(x, y, width)}</g>'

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
    front = stage.shadow("robot", 215, 1378, 180) + group(robot(stage.id("robot")), 215, 1080, 0.94, stage.id("robot-body"))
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
        stage.move("slide", f"sheet{index}", at, 0.5, **flight, to_scale=0, to_rotation=190, ease="power1.inOut")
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


def draw_pile_up(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle = group(clock(stage.id("clock")), 540, 830, 0.52, stage.id("clock-body"))
    front = stage.person("ana", 540, 1130, 1.12, 0, mouth="worried") + floor(stage.palette.floor, 1420)
    for index, (x, count, scale) in enumerate(((130, 19, 1.1), (955, 21, 1.1), (300, 11, 1), (790, 12, 1))):
        front += group(pile(stage.id(f"pile{index}"), count), x, 1430 + 14 * (index > 1), scale)
        stage.move("slide", f"pile{index} .paper", 0.1 + index * 0.4, 1.3, from_y=-1300, ease="bounce.out", stagger=0.03)
    front += "".join(group(sheet(), x, y, 0.55, stage.id(f"sheet{i}")) for i, (x, y) in enumerate(((200, 760), (880, 720))))
    front += ring(stage.id("ring"), 540, 1300, YELLOW, 260)
    stage.move("slide", "clock-body", 0.05, 0.5, from_scale=0.1)
    stage.move("spin", "clock-minute", 0.2, to=2160)
    stage.move("spin", "clock-hour", 0.2, to=180)
    stage.move("jump", "ana-body", 0.15, 0.93)
    stage.move("bob", "ana .head", 1.1, y=6, rotation=5, beat=0.25)
    stage.move("blink", "ana .eyes", 1.4, 0.12)
    for index in range(2):
        stage.move("bob", f"sheet{index}", 0.1, y=-60, rotation=30, beat=0.9)
    stage.impact(1.0, force=14)
    stage.impact(1.75, "ring", force=22)
    return stage.finish(middle, front)


def draw_confusion(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle, front = "", ""
    places = ((230, 940, 0.72, -700), (850, 940, 0.72, 700), (350, 1150, 0.8, -900), (740, 1150, 0.8, 900))
    for index, (x, y, scale, side) in enumerate(places):
        name, at = f"robot{index}", 0.15 + index * 0.16
        figure = shadow(x, y + 268 * scale, int(140 * scale)) + group(robot(stage.id(name)), x, y, scale, stage.id(f"{name}-body"))
        middle, front = (middle + figure, front) if index < 2 else (middle, front + figure)
        stage.move("slide", f"{name}-body", at, 0.55, from_x=side, from_rotation=side / 40)
        stage.move("wave", f"{name} .arm-right", at + 0.6, x=120, angle=40, beat=0.11 + index * 0.02)
        stage.move("wave", f"{name} .arm-left", at + 0.6, x=-120, angle=-40, beat=0.13 + index * 0.02)
        stage.move("bob", f"{name}-body", at + 0.6, y=-10, rotation=(-1) ** index * 7, beat=0.22 + index * 0.03)
    for index in range(6):
        front += group(sheet(), 130 + index * 164, 900 + (index % 3) * 60, 0.6, stage.id(f"sheet{index}"))
        flight = {"from_y": -900, "to_y": 640, "from_rotation": -60, "to_rotation": 120 + index * 30, "ease": "power1.in"}
        stage.move("slide", f"sheet{index}", 0.5 + index * 0.3, 0.9, **flight)
    front += floor(stage.palette.floor, 1420) + ring(stage.id("ring"), 545, 1080, YELLOW) + sparks(stage.id("spark"), 545, 1080, 18)
    stage.impact(1.05, "ring", "spark", force=26)
    stage.impact(1.9, force=18)
    return stage.finish(middle, front)


def draw_before_after(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    palette = stage.palette
    middle = f'<g id="{stage.id("sides")}">{side_split(stage.id("right"), "#4A4668", palette.main)}</g>'
    front = group(pile(stage.id("pile-a"), 15), 150, 1430, 1) + group(pile(stage.id("pile-b"), 10), 360, 1430, 1)
    front += group(sheet(), 260, 960, 0.8, stage.id("sheet")) + stage.person("ana", 800, 1130, 1.05, 0, arm=True)
    front += floor(palette.floor, 1420) + ring(stage.id("ring"), 800, 1130, YELLOW) + sparks(stage.id("spark"), 800, 1130, 18)
    for name, text, x, color, ink, at in (
        ("before", choice.labels[0], 262, WHITE, NAVY, 0.3),
        ("after", choice.labels[1], 806, YELLOW, NAVY, 1.35),
    ):
        front += group(message(text, color, ink), x, 770, 1.05, stage.id(name))
        stage.move("pop", name, at, 0.45)
    stage.move("slide", "pile-a .paper", 0.1, 0.8, from_y=-1300, ease="bounce.out", stagger=0.025)
    stage.move("slide", "pile-b .paper", 0.25, 0.7, from_y=-1300, ease="bounce.out", stagger=0.025)
    stage.move("bob", "sheet", 0.1, y=-70, rotation=34, beat=0.8)
    stage.move("slide", "right", 1.05, 0.3, from_x=1300, ease="power4.in")
    stage.impact(1.35, "ring", "spark", force=24)
    stage.move("jump", "ana-body", 1.35, 0.93)
    stage.move("wave", "ana .arm", 2.2, 0.75)
    return stage.finish(middle, front, slam=1.3)


def draw_steps(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    line = f'<path id="{stage.id("line")}" d="M244 830 V1270" stroke="{YELLOW}" stroke-width="22" fill="none" opacity="0" '
    middle = line + 'stroke-dasharray="440" stroke-dashoffset="440" stroke-linecap="round"/>'
    front = ""
    stage.move("draw", "line", 0.7, 1.4, length=440)
    for index, text in enumerate(choice.labels):
        name, y, at = f"card{index}", 830 + index * 220, 0.35 + index * 0.65
        front += group(card(stage.id(name), index + 1, text), 540, y, 1, stage.id(name))
        front += ring(stage.id(f"ring{index}"), 870, y, GREEN, 60) + sparks(stage.id(f"spark{index}"), 870, y, 10, (YELLOW, GREEN))
        side = -1100 if index % 2 else 1100
        stage.move("slide", name, at, 0.5, from_x=side, from_rotation=side / 60)
        stage.move("pop", f"{name}-done", at + 0.5, 0.45)
        stage.impact(at + 0.52, f"ring{index}", f"spark{index}", force=10)
    return stage.finish(middle, front, slam=0.5)


def draw_planning(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle = group(calendar(stage.id("month"), choice.labels[0]), 660, 1010, 1.08, stage.id("month-body"))
    middle += ring(stage.id("ring"), 660, 1080, YELLOW) + sparks(stage.id("spark"), 660, 1080, 18)
    front = stage.person("ana", 225, 1120, 1.08, 0, arm=True) + floor(stage.palette.floor, 1410)
    stage.move("slide", "month-body", 0.05, 0.65, from_y=1300, from_rotation=-18)
    stage.move("bob", "month-body", 0.8, y=-12, rotation=1.5, beat=0.7)
    stage.move("jump", "ana-body", 0.15, 0.93, height=900)
    stage.move("pop", f"month-body .{stage.id('month')}-day", 0.8, 1.5, stagger=0.1)
    stage.move("wave", "ana .arm", 1.0, 1.9, beat=0.2)
    stage.move("blink", "ana .eyes", 1.5, 0.12)
    stage.impact(2.32, "ring", "spark", force=20)
    return stage.finish(middle, front, slam=0.55)


def draw_bottleneck(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    path = f'<path id="{stage.id("flow")}" d="M190 860 H890 V1220 H190" fill="none" stroke="{WHITE}" stroke-width="26" '
    middle = path + 'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1760" stroke-dashoffset="1760" opacity="0"/>'
    alert = '<rect x="-11" y="-46" width="22" height="58" rx="11" fill="#fff"/><circle cy="36" r="13" fill="#fff"/>'
    places = ((190, 860), (540, 860), (890, 860), (890, 1220), (540, 1220), (190, 1220))
    for index, (x, y) in enumerate(places):
        middle += group(block("#E5383B" if index == 3 else GREEN, alert if index == 3 else ""), x, y, 1, stage.id(f"block{index}"))
        stage.move("pop", f"block{index}", 0.15 + index * 0.1, 0.45)
    front = ring(stage.id("ring"), 890, 1220, "#FF8A8A", 170) + sparks(stage.id("spark"), 890, 1220, 16, (YELLOW, WHITE))
    front += group(message(choice.labels[0], YELLOW, NAVY), 470, 1040, 1.1, stage.id("label"))
    front += group(magnifier(), 860, 1190, 1.05, stage.id("lens"))
    stage.move("draw", "flow", 0.3, 0.9, length=1760)
    stage.move("slide", "lens", 0.75, 0.95, from_x=-1000, from_y=-380, from_rotation=-40, ease="power2.inOut")
    stage.impact(1.72, "ring", "spark", force=22)
    stage.move("bob", "block3", 1.75, y=0, rotation=7, beat=0.1)
    stage.move("pop", "label", 1.8, 0.45)
    stage.move("bob", "lens", 1.75, y=-10, rotation=5, beat=0.4)
    return stage.finish(middle, front)


def draw_team(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    middle = group(robot(stage.id("robot")), 905, 1010, 0.8, stage.id("robot-body"))
    front = stage.person("left", 165, 1090, 0.88, 0) + stage.person("center", 415, 1070, 0.95, 1)
    front += stage.person("right", 665, 1090, 0.88, 2)
    table = f'<rect x="-20" y="1330" width="1120" height="46" rx="10" fill="#FF9A62" {S}/>'
    front += f'<rect x="-20" y="1370" width="1120" height="700" fill="{stage.palette.floor}" {S}/>{table}'
    front += group(laptop(), 540, 1334, 0.8) + ring(stage.id("ring"), 905, 1000, YELLOW, 200) + sparks(stage.id("spark"), 905, 1000)
    for index, (x, y, color) in enumerate(((190, 800, WHITE), (450, 760, YELLOW), (905, 730, "#6FE3FF"))):
        front += group(bubble(color, index == 2), x, y, 0.8, stage.id(f"bubble{index}"))
        stage.move("pop", f"bubble{index}", 1.1 + index * 0.4, 0.45)
        stage.move("bob", f"bubble{index}", 1.6 + index * 0.4, y=-12, rotation=3, beat=0.4)
    for name, at in (("left", 0.1), ("center", 0.22), ("right", 0.34)):
        stage.move("jump", f"{name}-body", at, 0.93)
        stage.move("bob", f"{name} .head", at + 1.0, y=-6, rotation=4, beat=0.35)
    stage.move("slide", "robot-body", 0.7, 0.55, from_x=700, from_rotation=20)
    stage.move("wave", "robot .arm-right", 1.3, x=120, angle=30, beat=0.17)
    stage.impact(1.9, "ring", "spark", force=16)
    return stage.finish(middle, front)


def draw_message(choice: SceneChoice, prefix: str, seconds: float) -> Drawing:
    stage = Stage(choice, prefix, seconds)
    received = group(message(choice.labels[1], WHITE, NAVY), -18, 120, 1, stage.id("received"))
    sent = group(message(choice.labels[0], "#CFC6FF", NAVY), 18, -110, 1, stage.id("sent"))
    middle = group(phone(stage.id("phone")) + sent + received, 690, 1050, 0.94, stage.id("phone-body"))
    middle += ring(stage.id("ring"), 865, 1333, YELLOW, 150) + sparks(stage.id("spark"), 865, 1333, 18)
    front = stage.person("ana", 215, 1130, 1.08, 0, arm=True) + floor(stage.palette.floor, 1430)
    front += confetti(stage.id("paper"), 690, 1200)
    stage.move("slide", "phone-body", 0.05, 0.65, from_y=1500, from_rotation=24)
    stage.move("jump", "ana-body", 0.15, 0.93, height=900)
    stage.move("wave", "ana .arm", 1.0, beat=0.16)
    stage.move("pop", "sent", 0.85, 0.45)
    stage.move("pop", "received", 1.35, 0.45)
    stage.move("slide", "phone-send", 1.85, 0.4, from_scale=0.6, ease="elastic.out(1.4,.35)")
    stage.move("bob", "phone-send", 2.3, y=-8, rotation=8, beat=0.2)
    stage.impact(1.9, "ring", "spark", force=22)
    stage.move("confetti", "paper", 1.9, 1.05)
    stage.move("blink", "ana .eyes", 1.2, 0.12)
    return stage.finish(middle, front, slam=0.55)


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
    "acumulo": Layout(
        "Pilhas de papel crescem em volta de uma pessoa preocupada e o relógio corre. Use para sobrecarga e atraso.",
        0,
        1,
        draw_pile_up,
    ),
    "confusao": Layout(
        "Quatro robôs se agitam ao mesmo tempo e papéis caem. Use para excesso de ferramentas ou falta de ordem.",
        0,
        0,
        draw_confusion,
    ),
    "antes_depois": Layout(
        "Tela dividida: papéis empilhados à esquerda e pessoa tranquila à direita. Use para contraste e mudança; "
        "os textos são os nomes dos dois lados, com até 12 caracteres.",
        2,
        1,
        draw_before_after,
    ),
    "passos": Layout(
        "Três cartões numerados entram em sequência. Use para listas, etapas e orientações; um texto por passo.",
        3,
        0,
        draw_steps,
    ),
    "planejamento": Layout(
        "Calendário com dias marcados um a um, ao lado de uma pessoa. Use para rotina, prazo e organização; "
        "o texto é o cabeçalho do calendário.",
        1,
        1,
        draw_planning,
    ),
    "gargalo": Layout(
        "Uma lupa percorre um fluxo de blocos e para no que trava. Use para diagnóstico e causa do problema; "
        "o texto é o nome do que trava.",
        1,
        0,
        draw_bottleneck,
    ),
    "equipe": Layout(
        "Três pessoas à mesa conversam com um robô. Use para reunião, colaboração e pessoas com a IA.",
        0,
        3,
        draw_team,
    ),
    "dm": Layout(
        "Celular com conversa, botão de enviar e confete. Só na última cena, para o convite; "
        "os textos são a mensagem da pessoa e a resposta da Vórtex.",
        2,
        1,
        draw_message,
    ),
}

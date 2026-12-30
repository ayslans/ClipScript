"""Peças SVG da Vórtex: contorno escuro, cor chapada e textos sempre escapados."""

from __future__ import annotations

import math
import random
from functools import lru_cache
from html import escape

from PIL import ImageFont

INK, WHITE, NAVY = "#14123A", "#FFFFFF", "#0B1030"
PURPLE, ORANGE, BLUE = "#7C5CFF", "#FF6C37", "#2F6BFF"
YELLOW, GREEN, PINK = "#FFD23F", "#1FBF75", "#FF8AD1"
S = f'stroke="{INK}" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"'
HIDDEN = ' opacity="0"'
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
LETTER_GAP = 2

# Pele, cabelo e camisa; a chave também define o corte de cabelo.
CAST = {
    "cacheado": ("#8D5524", "#241313", BLUE),
    "longo": ("#F1C27D", "#4A2512", ORANGE),
    "curto": ("#C68642", "#1B1B2F", GREEN),
}


@lru_cache(maxsize=256)
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size)


def text_width(text: str, size: int) -> float:
    return _font(size).getlength(text) + LETTER_GAP * len(text)


def text_size(text: str, size: int, max_width: int) -> int:
    """O maior tamanho, até o pedido, em que o texto cabe na largura."""
    while size > 12 and text_width(text, size) > max_width:
        size -= 2
    return size


def group(body: str, x: float = 0, y: float = 0, scale: float = 1, id: str = "", cls: str = "") -> str:
    """O grupo de fora posiciona; o de dentro é o que se anima."""
    names = (f' id="{id}"' if id else "") + (f' class="{cls}"' if cls else "")
    return f'<g transform="translate({x} {y}) scale({scale})"><g{names}>{body}</g></g>'


def title(id: str, text: str, y: int, size: int, color: str) -> str:
    """Título letra por letra; o contorno fica todo atrás, para uma letra não cobrir a vizinha."""
    size = text_size(text, size, 940)
    left = 540 - text_width(text, size) / 2
    outline, letters = "", ""
    for index, char in enumerate(text):
        if char == " ":
            continue
        x = left + text_width(text[: index + 1], size) - LETTER_GAP - _font(size).getlength(char) / 2
        for is_outline in (True, False):
            style = f'fill="{INK}" stroke="{INK}" stroke-width="30"' if is_outline else f'fill="{color}"'
            letter = (
                f'<g transform="translate({x:.1f} {y})"><g class="{id}-{index}"><text text-anchor="middle" '
                f'data-layout-allow-overlap="true" font-size="{size}" stroke-linejoin="round" {style}>'
                f"{escape(char)}</text></g></g>"
            )
            outline, letters = (outline + letter, letters) if is_outline else (outline, letters + letter)
    return f'<g id="{id}"><g class="title-outline">{outline}</g>{letters}</g>'


def burst(id: str, color: str, dark: str) -> str:
    step = math.pi / 14
    corner = lambda angle: f"{2200 * math.cos(angle):.0f} {2200 * math.sin(angle):.0f}"
    rays = "".join(f'<path d="M0 0 L{corner(2 * i * step)} L{corner((2 * i + 1) * step)}Z"/>' for i in range(14))
    glow = (
        f'<radialGradient id="{id}-glow"><stop offset="0" stop-color="#fff" stop-opacity=".45"/>'
        f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        f'<circle id="{id}-halo" cx="540" cy="900" r="760" fill="url(#{id}-glow)"/>'
    )
    base = f'<rect x="-300" y="-300" width="1700" height="2600" fill="{color}"/>'
    return base + group(f'<g fill="{dark}">{rays}</g>', 540, 820, 1, id) + glow


def floor(color: str, y: int = 1410) -> str:
    return (
        f'<rect x="-300" y="{y}" width="1680" height="1100" fill="{color}"/>'
        f'<rect x="-300" y="{y}" width="1680" height="14" fill="#fff" opacity=".25"/>'
    )


def shadow(x: float, y: float, width: int = 190) -> str:
    return f'<ellipse cx="{x}" cy="{y}" rx="{width}" ry="24" fill="#000" opacity=".28"/>'


def ring(id: str, x: float, y: float, color: str = WHITE, radius: int = 300) -> str:
    circle = f'<circle id="{id}" r="{radius}" fill="none" stroke="{color}" stroke-width="40" opacity="0"/>'
    return f'<g transform="translate({x} {y})">{circle}</g>'


def sparks(id: str, x: float, y: float, count: int = 14, colors: tuple[str, ...] = (YELLOW, WHITE, ORANGE)) -> str:
    rays = "".join(
        f'<g transform="rotate({360 / count * i:.0f})"><rect class="{id}-ray" x="-7" y="-60" width="14" height="60" '
        f'rx="7" fill="{colors[i % len(colors)]}" opacity="0"/></g>'
        for i in range(count)
    )
    return f'<g transform="translate({x} {y})"><g id="{id}">{rays}</g></g>'


def particles(id: str, colors: tuple[str, ...], count: int = 18) -> str:
    # Semente fixa pelo id: o mesmo plano sempre gera o mesmo desenho.
    pick, items = random.Random(id), ""
    for _ in range(count):
        x, y, scale, color = pick.randint(20, 1060), pick.randint(60, 1500), pick.uniform(0.5, 1.5), pick.choice(colors)
        shape = pick.choice(
            (
                f'<circle r="13" fill="{color}"/>',
                f'<path d="M-16 0H16M0 -16V16" stroke="{color}" stroke-width="9" stroke-linecap="round"/>',
                f'<path d="M0 -16L15 12H-15Z" fill="none" stroke="{color}" stroke-width="7" stroke-linejoin="round"/>',
                f'<rect x="-11" y="-11" width="22" height="22" rx="5" fill="{color}"/>',
            )
        )
        items += (
            f'<g transform="translate({x} {y}) scale({scale:.2f})">'
            f'<g class="{id}-bit" data-v="{scale:.2f}" opacity=".75">{shape}</g></g>'
        )
    return f'<g id="{id}">{items}</g>'


def confetti(id: str, x: float, y: float, count: int = 48) -> str:
    colors = (ORANGE, YELLOW, PURPLE, WHITE, GREEN, PINK)
    bits = "".join(
        f'<rect class="{id}-bit" x="-13" y="-20" width="26" height="40" rx="6" fill="{colors[i % 6]}" opacity="0"/>'
        for i in range(count)
    )
    return f'<g transform="translate({x} {y})"><g id="{id}">{bits}</g></g>'


def brand() -> str:
    mark = (
        f'<path d="M-24 -20 L-6 22 L8 22 L18 -4 L4 -4 L1 4 L-9 -20Z" fill="{NAVY}"/>'
        f'<circle cx="19" cy="-15" r="7" fill="{ORANGE}"/>'
    )
    pill = f'<rect x="-190" y="-42" width="380" height="84" rx="42" fill="#fff" stroke="{INK}" stroke-width="6"/>'
    name = f'<text x="-98" y="14" font-size="40" fill="{NAVY}">VÓRTEX <tspan fill="{PURPLE}">AI</tspan></text>'
    return group(pill + group(mark, -138, 0, 1.15) + name, 540, 190)


def person(id: str, look: str, mouth: str = "smile", arm: bool = False) -> str:
    """Bocas "smile" e "worried" ficam as duas no desenho; só uma aparece."""
    skin, hair, shirt = CAST[look]
    hairs = {
        "curto": f'<path d="M-92 -10 Q-104 -118 0 -122 Q104 -118 92 -10 Q82 -58 40 -66 Q-20 -52 -60 -70 Q-84 -50 -92 -10Z" fill="{hair}" {S}/>',
        "cacheado": "".join(f'<circle cx="{x}" cy="{y}" r="36" fill="{hair}" {S}/>' for x, y in [(-80,-40),(-62,-84),(-20,-108),(26,-108),(66,-82),(84,-38)])
                    + f'<path d="M-78 -40 Q0 -112 78 -40 Q0 -78 -78 -40Z" fill="{hair}"/>',
        "longo": f'<path d="M-92 -6 Q-100 -120 0 -122 Q100 -120 92 -6 Q70 -60 10 -74 Q-50 -62 -92 -6Z" fill="{hair}" {S}/>',
    }
    back = f'<path d="M-100 -20 Q-112 -130 0 -130 Q112 -130 100 -20 L112 130 L-112 130Z" fill="{hair}" {S}/>' if look == "longo" else ""
    mouths = {"smile": f'<path d="M-30 40 Q0 74 30 40Z" fill="#fff" {S}/>', "worried": f'<path d="M-24 52 Q-10 38 0 52 Q12 64 26 50" fill="none" {S}/>'}
    eyes = "".join(f'<ellipse cx="{x}" cy="0" rx="20" ry="24" fill="#fff" stroke="{INK}" stroke-width="5"/><circle class="pupil" cx="{x}" cy="3" r="10" fill="{INK}"/>' for x in (-34, 34))
    m = "".join(f'<g class="mouth-{k}"{"" if k == mouth else HIDDEN}>{v}</g>' for k, v in mouths.items())
    body = (back + f'<path d="M-160 330 Q-168 150 -64 126 L64 126 Q168 150 160 330Z" fill="{shirt}" {S}/>'
            f'<path d="M-34 70 V128 Q0 160 34 128 V70Z" fill="{skin}" {S}/>')
    head = (f'<circle cx="-88" cy="10" r="18" fill="{skin}" {S}/><circle cx="88" cy="10" r="18" fill="{skin}" {S}/>'
            f'<path d="M-86 -20 Q-88 98 0 100 Q88 98 86 -20 Q80 -98 0 -98 Q-80 -98 -86 -20Z" fill="{skin}" {S}/>'
            f'<circle cx="-58" cy="36" r="13" fill="#FF7E6B" opacity=".45"/><circle cx="58" cy="36" r="13" fill="#FF7E6B" opacity=".45"/>'
            f'<g class="eyes">{eyes}</g><g class="brows" fill="none" {S}><path d="M-54 -38 Q-34 -50 -16 -38"/><path d="M16 -38 Q34 -50 54 -38"/></g>{m}{hairs[look]}')
    a = f'<g class="arm"><path d="M128 190 Q210 190 214 70" fill="none" stroke="{INK}" stroke-width="66" stroke-linecap="round"/><path d="M128 190 Q210 190 214 90" fill="none" stroke="{shirt}" stroke-width="50" stroke-linecap="round"/><circle cx="214" cy="52" r="34" fill="{skin}" {S}/></g>' if arm else ""
    return f'<g id="{id}">{a}{body}<g class="head">{head}</g></g>'


def robot(id: str) -> str:
    v = f'<path d="M-44 -36 L-12 40 L14 40 L34 -8 L8 -8 L2 8 L-16 -36Z" fill="#fff"/><circle cx="36" cy="-28" r="12" fill="{ORANGE}"/>'
    arm = lambda cls, k: f'<g class="{cls}"><path d="M{k*120} 190 Q{k*200} 200 {k*196} 96" fill="none" stroke="{INK}" stroke-width="58" stroke-linecap="round"/><path d="M{k*120} 190 Q{k*200} 200 {k*196} 112" fill="none" stroke="#D9D4FF" stroke-width="42" stroke-linecap="round"/><circle cx="{k*196}" cy="82" r="32" fill="{ORANGE}" {S}/></g>'
    return (f'<g id="{id}">{arm("arm-left",-1)}{arm("arm-right",1)}'
        f'<path d="M-130 340 V190 Q-130 130 -70 130 H70 Q130 130 130 190 V340Z" fill="{PURPLE}" {S}/>' + group(v, 0, 230, 1.05)
        + f'<rect x="-28" y="96" width="56" height="42" fill="#B9B0FF" {S}/><g class="head"><path d="M0 -100 V-146" {S}/><circle class="antenna" cx="0" cy="-158" r="22" fill="{ORANGE}" {S}/>'
        f'<rect x="-156" y="-34" width="36" height="76" rx="16" fill="#B9B0FF" {S}/><rect x="120" y="-34" width="36" height="76" rx="16" fill="#B9B0FF" {S}/>'
        f'<rect x="-134" y="-100" width="268" height="204" rx="66" fill="#F4F2FF" {S}/><rect x="-104" y="-66" width="208" height="136" rx="44" fill="{NAVY}"/>'
        f'<g class="eyes" fill="#6FE3FF"><rect x="-64" y="-34" width="32" height="50" rx="16"/><rect x="32" y="-34" width="32" height="50" rx="16"/></g>'
        f'<path d="M-24 34 Q0 54 24 34" fill="none" stroke="#6FE3FF" stroke-width="9" stroke-linecap="round"/></g></g>')


def sheet(color: str = "#CFD6F5") -> str:
    return f'<g><rect x="-70" y="-90" width="140" height="180" rx="12" fill="#fff" {S}/><rect x="-46" y="-62" width="64" height="16" rx="8" fill="{ORANGE}"/>' + "".join(f'<rect x="-46" y="{y}" width="{w}" height="12" rx="6" fill="{color}"/>' for y, w in [(-24,92),(4,80),(32,92),(58,56)]) + "</g>"


def pile(id: str, count: int) -> str:
    return f'<g id="{id}">' + "".join(f'<rect class="paper" x="{-95+((i*37)%17)-8}" y="{-26*(i+1)}" width="190" height="26" rx="5" fill="{"#fff" if i%2 else "#E4E8FF"}" {S}/>' for i in range(count)) + "</g>"


def city(id: str) -> str:
    b = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="600" fill="{c}"/>' + "".join(f'<rect x="{x+16+30*k}" y="{y+24+46*j}" width="15" height="22" fill="#FFE08A" opacity="{.9 if (k*3+j*5+x)%4 else .25}"/>' for k in range((w-20)//30) for j in range(7))
        for x, y, w, c in [(130,560,120,"#7A4BD6"),(240,480,130,"#5B35B8"),(362,610,110,"#8D5BE8"),(600,520,130,"#6A41C9"),(722,440,120,"#5B35B8"),(836,590,120,"#8D5BE8")])
    sky = f'<linearGradient id="{id}-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FF7A59"/><stop offset="1" stop-color="#FFC46B"/></linearGradient>'
    return sky + f'<clipPath id="{id}-window"><rect x="120" y="560" width="840" height="420" rx="26"/></clipPath><g clip-path="url(#{id}-window)"><rect x="100" y="540" width="900" height="460" fill="url(#{id}-sky)"/><circle cx="540" cy="720" r="74" fill="#FFE9B0"/>{b}</g><rect x="120" y="560" width="840" height="420" rx="26" fill="none" stroke="#2A1D6B" stroke-width="20"/><path d="M540 560V980" stroke="#2A1D6B" stroke-width="14"/>'


def desk(color: str = "#3A2A9A") -> str:
    return f'<rect x="-20" y="1175" width="1120" height="760" fill="{color}" {S}/><rect x="-20" y="1140" width="1120" height="46" fill="#FF9A62" {S}/>'


def laptop() -> str:
    return f'<rect x="-130" y="-170" width="260" height="168" rx="16" fill="#DDE2FF" {S}/><path d="M-22 -100 L-4 -58 L8 -58 L20 -84" fill="none" stroke="{PURPLE}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>'


def clock(id: str) -> str:
    ticks = "".join(f'<rect x="-6" y="-218" width="12" height="{36 if i%3==0 else 20}" rx="6" fill="{INK}" transform="rotate({i*30})"/>' for i in range(12))
    return (f'<circle r="262" fill="{ORANGE}" {S}/><circle r="226" fill="#fff" {S}/>{ticks}'
            f'<g id="{id}-hour"><rect x="-11" y="-122" width="22" height="140" rx="11" fill="{INK}"/></g><g id="{id}-minute"><rect x="-8" y="-182" width="16" height="204" rx="8" fill="{PURPLE}"/></g><circle r="22" fill="{ORANGE}" {S}/>')


def panel(id: str, labels: list[str]) -> str:
    rows = "".join(group(f'<rect x="-250" y="-46" width="500" height="92" rx="24" fill="#EFECFF"/><text x="-140" y="16" font-size="{text_size(t, 46, 370)}" fill="{NAVY}">{escape(t)}</text>'
        + group(f'<circle r="32" fill="#1FBF75" {S}/><path d="M-13 1 L-3 12 L15 -10" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>', -196, 0, 1, f"{id}-check{i}"), 0, y, 1, f"{id}-row{i}")
        for i, (t, y) in enumerate(zip(labels, (-96, 22, 140), strict=True)))
    return (f'<rect x="-300" y="-250" width="600" height="480" rx="40" fill="#fff" {S}/><path d="M-300 -166 V-210 Q-300 -250 -260 -250 H260 Q300 -250 300 -210 V-166Z" fill="{NAVY}" {S}/>'
            + "".join(f'<circle cx="{x}" cy="-208" r="13" fill="{c}"/>' for x, c in [(-256,"#FF6B6B"),(-218,"#FFD23F"),(-180,"#2ED18A")]) + rows)


def preview(id: str, button: str) -> str:
    return (f'<rect x="-260" y="-300" width="520" height="560" rx="36" fill="#fff" {S}/><path d="M-260 -200 V-264 Q-260 -300 -224 -300 H224 Q260 -300 260 -264 V-200Z" fill="{PURPLE}" {S}/><text text-anchor="middle" y="-228" font-size="56" fill="#fff">PRÉVIA</text>'
        + "".join(f'<rect class="bar" x="{-190+i*78}" y="{20-h}" width="54" height="{h}" rx="10" fill="{c}"/>' for i, (h, c) in enumerate([(70,"#BDB2FF"),(120,BLUE),(96,"#BDB2FF"),(168,ORANGE),(134,PURPLE)]))
        + f'<rect x="-200" y="20" width="400" height="8" rx="4" fill="{INK}"/><rect x="-200" y="56" width="300" height="16" rx="8" fill="#CFD6F5"/>'
        + group(f'<rect x="-190" y="-52" width="380" height="104" rx="52" fill="#1FBF75" {S}/><text text-anchor="middle" y="19" font-size="{text_size(button, 52, 330)}" fill="#fff">{escape(button)}</text>', 0, 170, 1, f"{id}-button"))


def cursor() -> str:
    return f'<path d="M0 0 L0 112 L28 88 L50 134 L76 122 L54 78 L92 76Z" fill="#fff" {S}/>'


def card(id: str, number: int, text: str) -> str:
    size = text_size(text, 58, 520)
    return (
        f'<rect x="-400" y="-90" width="800" height="180" rx="40" fill="#fff" {S}/>'
        f'<circle cx="-296" r="58" fill="{ORANGE}" {S}/>'
        f'<text x="-296" y="26" text-anchor="middle" font-size="72" fill="#fff">{number}</text>'
        f'<text x="-200" y="20" font-size="{size}" fill="{NAVY}">{escape(text)}</text>'
        + group(check_mark(), 330, 0, 1, f"{id}-done")
    )


def check_mark() -> str:
    tick = 'd="M-13 1 L-3 12 L15 -10" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round"'
    return f'<circle r="32" fill="{GREEN}" {S}/><path {tick} stroke-linejoin="round"/>'


def calendar(id: str, heading: str) -> str:
    cells = ""
    for index in range(12):
        x, y = -210 + 140 * (index % 4), -90 + 130 * (index // 4)
        cells += f'<rect x="{x - 54}" y="{y - 50}" width="108" height="100" rx="20" fill="#EFECFF"/>'
        cells += group(check_mark(), x, y, 1.1, "", f"{id}-day")
    rings = "".join(f'<rect x="{x}" y="-330" width="26" height="70" rx="13" fill="{INK}"/>' for x in (-190, 164))
    return (
        f'<rect x="-300" y="-300" width="600" height="560" rx="40" fill="#fff" {S}/>'
        f'<path d="M-300 -170 V-260 Q-300 -300 -260 -300 H260 Q300 -300 300 -260 V-170Z" fill="{ORANGE}" {S}/>'
        f'<text y="-212" text-anchor="middle" font-size="{text_size(heading, 62, 480)}" fill="#fff">'
        f"{escape(heading)}</text>{cells}{rings}"
    )


def block(color: str, icon: str = "") -> str:
    lines = '<rect x="-52" y="-20" width="104" height="14" rx="7" fill="#fff"/>'
    lines += '<rect x="-52" y="12" width="70" height="14" rx="7" fill="#fff" opacity=".7"/>'
    return f'<rect x="-100" y="-75" width="200" height="150" rx="32" fill="{color}" {S}/>{icon or lines}'


def magnifier() -> str:
    return (
        f'<path d="M92 92 L190 190" stroke="{INK}" stroke-width="62" stroke-linecap="round"/>'
        f'<path d="M96 96 L186 186" stroke="{YELLOW}" stroke-width="44" stroke-linecap="round"/>'
        f'<circle r="128" fill="#fff" fill-opacity=".18" stroke="{INK}" stroke-width="50"/>'
        f'<circle r="128" fill="none" stroke="{YELLOW}" stroke-width="32"/>'
        '<path d="M-70 -50 Q-40 -92 10 -92" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round"/>'
    )


def bubble(color: str, flip: bool = False) -> str:
    side = -1 if flip else 1
    return (
        f'<path d="M-120 -70 H120 Q150 -70 150 -40 V30 Q150 60 120 60 H{side * 20} L{side * -50} 104 L{side * -44} 60 '
        f'H-120 Q-150 60 -150 30 V-40 Q-150 -70 -120 -70Z" fill="{color}" {S}/>'
        + "".join(f'<circle cx="{x}" cy="-4" r="15" fill="{INK}"/>' for x in (-56, 0, 56))
    )


def message(text: str, color: str, ink: str) -> str:
    size = text_size(text, 48, 400)
    width = max(int(text_width(text, size)) + 80, 180)
    return (
        f'<rect x="{-width // 2}" y="-52" width="{width}" height="104" rx="44" fill="{color}" {S}/>'
        f'<text y="{size // 3}" text-anchor="middle" font-size="{size}" fill="{ink}">{escape(text)}</text>'
    )


def phone(id: str) -> str:
    plane = '<path d="M-26 -24 L30 0 L-26 24 L-14 0Z" fill="#fff"/>'
    return (
        f'<rect x="-300" y="-400" width="600" height="800" rx="76" fill="{NAVY}" {S}/>'
        '<rect x="-268" y="-366" width="536" height="732" rx="50" fill="#F1EEFF"/>'
        f'<path d="M-268 -250 V-316 Q-268 -366 -218 -366 H218 Q268 -366 268 -316 V-250Z" fill="{PURPLE}"/>'
        f'<circle cx="-196" cy="-306" r="36" fill="#fff"/><path d="M-214 -322 L-201 -290 L-190 -290 L-180 -314" '
        f'fill="none" stroke="{PURPLE}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>'
        '<rect x="-136" y="-326" width="190" height="20" rx="10" fill="#fff"/>'
        '<rect x="-136" y="-294" width="120" height="14" rx="7" fill="#fff" opacity=".6"/>'
        '<rect x="-236" y="262" width="350" height="78" rx="39" fill="#fff"/>'
        + group(f'<circle r="48" fill="{ORANGE}" {S}/>{plane}', 186, 301, 1, f"{id}-send")
    )


def side_split(id: str, left: str, right: str) -> str:
    """Duas metades com uma divisa inclinada; a da direita entra depois."""
    base = f'<rect x="-300" y="-300" width="1700" height="2600" fill="{left}"/>'
    half = f'<path d="M590 -300 H1700 V2300 H490Z" fill="{right}"/><path d="M590 -300 L490 2300" stroke="#fff" stroke-width="16"/>'
    return base + f'<g id="{id}">{half}</g>'

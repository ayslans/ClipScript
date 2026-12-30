"""Folha com todos os desenhos, para aprovação: python -m app.agent.drawings.sheet saida.png"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.agent.drawings.composition import write_composition
from app.agent.drawings.layouts import COLORS, LAYOUTS, SceneChoice
from app.agent.drawings.pieces import CAST, FONT
from app.agent.tools.hyperframes import validate_project_impl

SECONDS, MOMENT = 3, 0.7
COLUMNS, WIDTH, HEIGHT, CAPTION = 4, 360, 640, 60
LABELS = ("Primeiro", "Segundo", "Terceiro")


def write_sheet(output: Path) -> None:
    looks, colors = list(CAST), list(COLORS)
    scenes = []
    for index, (name, layout) in enumerate(LAYOUTS.items()):
        choice = SceneChoice(
            index=index,
            layout=name,
            title_top="TÍTULO DA",
            title_bottom="CENA",
            labels=list(LABELS[: layout.labels]),
            color=colors[index % 3],
            cast=[looks[(index + seat) % 3] for seat in range(layout.people)],
        )
        scenes.append((index * SECONDS, (index + 1) * SECONDS, choice))
    duration = len(scenes) * SECONDS
    words = [{"word": "Legenda", "start": time, "end": time + 0.9} for time in range(duration)]
    with tempfile.TemporaryDirectory() as folder:
        write_composition(scenes, words, duration, Path(folder) / "scenes")
        times = [(index + MOMENT) * SECONDS for index in range(len(scenes))]
        report = validate_project_impl(f"{folder}/scenes", f"{folder}/frames", times, folder, only_samples=True)
        if not report["ok"]:
            raise SystemExit(report["errors"])
        rows = -(-len(scenes) // COLUMNS)
        page = Image.new("RGB", (COLUMNS * WIDTH, rows * (HEIGHT + CAPTION)), "white")
        pen, font = ImageDraw.Draw(page), ImageFont.truetype(FONT, 30)
        for index, (name, path) in enumerate(zip(LAYOUTS, report["snapshots"], strict=True)):
            x, y = index % COLUMNS * WIDTH, index // COLUMNS * (HEIGHT + CAPTION)
            with Image.open(path) as frame:
                page.paste(frame.convert("RGB").resize((WIDTH, HEIGHT)), (x, y))
            pen.text((x + WIDTH / 2, y + HEIGHT + CAPTION / 2), name, "black", font, anchor="mm")
        page.save(output)


if __name__ == "__main__":
    write_sheet(Path(sys.argv[1]))

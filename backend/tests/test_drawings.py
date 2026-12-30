import itertools
import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree

import pytest

from app.agent.drawings import composition, layouts, pieces, sheet
from app.agent.drawings.layouts import LAYOUTS, SceneChoice
from app.agent.tools.hyperframes import validate_project_impl

pytestmark = pytest.mark.skipif(not Path(pieces.FONT).is_file(), reason="requer a fonte Inter")
MOTION_JS = Path(composition.__file__).with_name("motion.js").read_text(encoding="utf-8")


def choice(name, index=0, top="A IA DEVOLVE", bottom="TEMPO", color="roxo"):
    layout = LAYOUTS[name]
    labels = ["Organizar", "Resumir", "Preparar a prévia"][: layout.labels]
    cast = ["cacheado", "curto", "longo"][: layout.people]
    return SceneChoice(
        index=index, layout=name, title_top=top, title_bottom=bottom, labels=labels, color=color, cast=cast
    )


def parse(drawing):
    layers = drawing.background + drawing.middle + drawing.front + drawing.title
    return ElementTree.fromstring(f"<svg>{layers}</svg>")


@pytest.mark.parametrize("seconds", [2.5, 6])
@pytest.mark.parametrize("name", LAYOUTS)
def test_layout_is_valid_svg_and_motions_fit(name, seconds):
    drawing = LAYOUTS[name].draw(choice(name), "c7", seconds)
    tree = parse(drawing)
    ids = [node.get("id") for node in tree.iter() if node.get("id")]
    assert len(ids) == len(set(ids)) and all(i.startswith("c7-") for i in ids)
    classes = {name for node in tree.iter() for name in (node.get("class") or "").split()}
    for motion in drawing.motions:
        assert f"  {motion.kind}(" in MOTION_JS, motion.kind
        assert motion.at >= 0 and motion.duration > 0 and motion.at + motion.duration <= seconds + 0.001, motion
        parts = [part for selector in motion.target.split(",") for part in selector.split()]
        for part in parts:
            assert part[1:] in (ids if part[0] == "#" else classes) or part == "#c7", motion
    assert {"camera", "shake"} <= {motion.kind for motion in drawing.motions}


@pytest.mark.parametrize("name", LAYOUTS)
def test_text_is_escaped(name):
    evil = 'P&D <b>"já"</b>'
    scene = choice(name, top=evil, bottom="A<b>").model_copy(update={"labels": [evil] * LAYOUTS[name].labels})
    tree = parse(LAYOUTS[name].draw(scene, "c0", 3))
    assert not list(tree.iter("b"))
    texts = ["".join(node.itertext()) for node in tree.iter("text")]
    assert texts.count(evil) == LAYOUTS[name].labels
    assert "<" in texts and "&" in texts  # o título vem letra por letra


def test_long_text_shrinks():
    size = pieces.text_size("W" * 18, 118, 960)
    assert size < 118 and pieces.text_width("W" * 18, size) <= 960
    assert pieces.text_size("OI", 118, 960) == 118


WORDS = [
    {"word": word, "start": index * 0.5, "end": index * 0.5 + 0.4}
    for index, word in enumerate(['substituir', 'ninguém,', 'e', 'sim', 'para', 'devolver', 'muito', 'mais', '"tempo"', '<b>&</b>', 'fim.'])
]


def write(folder, names=("duvida", "tempo", "agente", "decisao", "tempo"), seconds=3.0):
    scenes = [(i * seconds, (i + 1) * seconds, choice(name, i)) for i, name in enumerate(names)]
    return composition.write_composition(scenes, WORDS, len(names) * seconds, folder)


def test_composition_covers_the_video(tmp_path):
    write(tmp_path)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    clips = re.findall(r'id="c\d" class="clip" data-start="([\d.]+)" data-duration="([\d.]+)"', page)
    spans = [(float(start), float(start) + float(size)) for start, size in clips]
    assert len(spans) == 5 and spans[0][0] == 0 and spans[-1][1] == pytest.approx(15)
    assert all(a[1] > b[0] for a, b in itertools.pairwise(spans))
    assert 'data-start="0" data-duration="15.0"' in page and "VÓRTEX" in page


def test_caption_breaks_at_punctuation():
    groups = [[word["word"] for word in group] for group in composition.caption_groups(WORDS)]
    assert groups[:3] == [["substituir", "ninguém,"], ["e", "sim", "para", "devolver"], ["muito", "mais", '"tempo"', "<b>&</b>"]]


def test_caption_follows_the_words(tmp_path):
    write(tmp_path)
    data = json.loads(re.search(r"const MOTIONS = (.*);\n", (tmp_path / "main.js").read_text(encoding="utf-8"))[1])
    assert [time for caption in data["captions"] for time in caption["words"]] == [word["start"] for word in WORDS]
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in page and 'data-track-kind="captions"' in page


def test_transitions_alternate_in_video_time(tmp_path):
    motions = write(tmp_path)
    cuts = [motion for motion in motions if motion.kind in ("whip", "iris", "dive")]
    assert [(motion.kind, motion.at) for motion in cuts] == [("whip", 3), ("iris", 6), ("dive", 9), ("whip", 12)]
    second = [motion.at for motion in motions if motion.target.startswith("#c1-")]
    assert second and min(second) >= 3 and max(second) < 6


def test_main_js_only_carries_data(tmp_path):
    write(tmp_path)
    first, rest = (tmp_path / "main.js").read_text(encoding="utf-8").split("\n", 1)
    assert rest == MOTION_JS and re.fullmatch(r"const MOTIONS = \{.*\};", first) and "<" not in first


def test_catalog_is_complete():
    expected = "duvida tempo agente decisao acumulo confusao antes_depois passos planejamento gargalo equipe dm"
    assert set(LAYOUTS) == set(expected.split())


def test_sheet_has_every_layout(monkeypatch, tmp_path):
    from PIL import Image

    def snapshots(project, folder, times, root, only_samples):
        paths = [Path(folder) / f"frame-{i:02d}.png" for i in range(len(times))]
        for path in paths:
            path.parent.mkdir(exist_ok=True)
            Image.new("RGB", (1080, 1920), "purple").save(path)
        return {"ok": True, "errors": "", "snapshots": [str(path) for path in paths]}

    monkeypatch.setattr(sheet, "validate_project_impl", snapshots)
    sheet.write_sheet(tmp_path / "folha.png")
    assert Image.open(tmp_path / "folha.png").size == (4 * 360, 3 * 700)


def test_every_catalog_entry_is_described():
    assert all(layout.description and layout.labels <= 3 and layout.people <= 3 for layout in LAYOUTS.values())
    assert set(layouts.COLORS) == {"roxo", "laranja", "azul"}


@pytest.mark.skipif(not shutil.which("npx"), reason="requer o HyperFrames")
def test_hyperframes_accepts_the_composition(tmp_path):
    names = list(LAYOUTS)
    write(tmp_path / "p", names)
    middles = [i * 3 + 2.2 for i in range(len(names))]
    report = validate_project_impl(str(tmp_path / "p"), str(tmp_path / "s"), middles, str(tmp_path), only_samples=True)
    assert report["ok"], report["errors"]
    assert len(report["snapshots"]) == len(names)


def test_previous_scene_lasts_until_the_iris_covers_the_corners():
    # O círculo começa 0,06 s antes do corte e só alcança os cantos perto do fim.
    assert composition.TAIL >= dict(composition.TRANSITIONS)["iris"] - 0.06


@pytest.mark.parametrize("name", [name for name in LAYOUTS])
def test_shadow_waits_for_who_jumps_in(name):
    drawing = LAYOUTS[name].draw(choice(name, 0), "c0", 5)
    jumps = {m.target: m.at for m in drawing.motions if m.kind == "jump"}
    fades = {m.target: m.at for m in drawing.motions if m.kind == "fade"}
    assert all(fades[target.replace("-body", "-shadow")] >= at for target, at in jumps.items())


def test_flying_sheets_vanish_at_the_panel():
    motions = LAYOUTS["agente"].draw(choice("agente", 0), "c0", 6).motions
    assert {m.options["to_scale"] for m in motions if m.kind == "slide" and "sheet" in m.target} == {0}

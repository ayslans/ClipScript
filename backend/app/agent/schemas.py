from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agent.drawings.layouts import LAYOUTS, SceneChoice
from app.agent.tools.emotion import Emotion
from app.agent.tools.scene_renderer import ICONS


class StoryboardBeat(BaseModel):
    start: float
    end: float
    kind: Literal["hook", "caption_karaoke", "stat_card", "title", "cta"]
    content: str
    visual_notes: str


class Storyboard(BaseModel):
    title: str
    duration: float
    beats: list[StoryboardBeat]


class Scene(BaseModel):
    start: float = Field(description="Início da cena em segundos.")
    title: str = Field(description="Título de 2 a 5 palavras em português.")
    icon: Literal[*ICONS]


class ScenePlan(BaseModel):
    scenes: list[Scene] = Field(min_length=1)


class NarrationScript(BaseModel):
    theme: str = Field(description="Tema do exemplo em uma frase.")
    text: str = Field(min_length=1, description="Roteiro em português, com 70 a 75 palavras.")


class SpeechParts(BaseModel):
    """As três partes de um roteiro da semana, já como texto falado."""

    hook: str
    development: str
    cta: str


class SpeechCheck(BaseModel):
    is_direction: bool = Field(
        description="Verdadeiro se o trecho orienta quem produz o vídeo, em vez de ser a fala do narrador."
    )
    spoken: str = Field(description="A fala que substitui o trecho; vazia quando is_direction é falso.")


class SoundPlan(BaseModel):
    emotions: list[Emotion] = Field(description="Uma emoção por frase, na ordem das frases.")
    mood: str = Field(description="Clima da música de fundo.")


class PlannedScene(SceneChoice):
    layout: Literal[*LAYOUTS] = Field(description="Nome do desenho.")


class AnimationPlan(BaseModel):
    scenes: list[PlannedScene]


class FootageTerm(BaseModel):
    index: int = Field(description="Número do trecho da fala.")
    term: str = Field(description="Termo de busca em inglês, com 1 a 3 palavras.")


class FootagePlan(BaseModel):
    terms: list[FootageTerm]


class HyperFramesCodeBundle(BaseModel):
    index_html: str = Field(description="Código completo de scenes/index.html")
    styles_css: str = Field(description="Código completo de scenes/styles.css")
    main_js: str = Field(description="Código completo de scenes/main.js com GSAP")


class VisualReview(BaseModel):
    approved: bool
    issues: list[str] = Field(
        default_factory=list,
        description="Problemas encontrados: overflow, corte em safe zone, baixo contraste, etc.",
    )

from __future__ import annotations

from typing import Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy
from openai import APIConnectionError

from app.agent.nodes.animation import animate_node, plan_animation_node
from app.agent.nodes.audio import ingest_node, preprocess_audio_node, transcribe_node
from app.agent.nodes.narration import (
    narrate_node,
    prepare_speech_node,
    write_script_node,
)
from app.agent.nodes.overlay import generate_code_node, storyboard_node, validate_node
from app.agent.nodes.rendering import fail_node, plan_scenes_node, render_node
from app.agent.nodes.sound import direct_sound_node
from app.agent.state import PipelineState

# Uma queda de conexão repete só a etapa, em vez de perder a narração pronta. As esperas somam 12 minutos;
# se a OpenAI aceitar o pedido e não responder, os prazos de `llm.py` levam a etapa a cerca de uma hora.
CONNECTION_RETRY = RetryPolicy(
    initial_interval=30, backoff_factor=2, max_interval=300, max_attempts=6, retry_on=APIConnectionError
)


def route_input(state: PipelineState) -> Literal["ingest", "prepare_speech"]:
    return "prepare_speech" if state["script_path"] else "ingest"


def route_after_transcribe(state: PipelineState) -> Literal["write_script", "storyboard", "plan_scenes"]:
    if state["voice_dir"]:
        return "write_script"
    return "storyboard" if state["metadata"]["has_video"] else "plan_scenes"


def route_after_validation(state: PipelineState) -> Literal["render", "retry", "fail"]:
    if state["validation_passed"]:
        return "render"
    if state["attempt"] < state["max_attempts"]:
        return "retry"
    return "fail"


def build_video_agent_graph():
    workflow = StateGraph(PipelineState)
    workflow.set_node_defaults(retry_policy=CONNECTION_RETRY)

    workflow.add_node("ingest", ingest_node)
    workflow.add_node("preprocess_audio", preprocess_audio_node)
    workflow.add_node("transcribe", transcribe_node)
    workflow.add_node("write_script", write_script_node)
    workflow.add_node("prepare_speech", prepare_speech_node)
    workflow.add_node("narrate", narrate_node)
    workflow.add_node("direct_sound", direct_sound_node)
    workflow.add_node("plan_animation", plan_animation_node)
    workflow.add_node("animate", animate_node)
    workflow.add_node("plan_scenes", plan_scenes_node)
    workflow.add_node("storyboard", storyboard_node)
    workflow.add_node("generate_code", generate_code_node)
    workflow.add_node("validate", validate_node)
    workflow.add_node("render", render_node)
    workflow.add_node("fail", fail_node)

    workflow.add_conditional_edges(START, route_input)
    workflow.add_edge("ingest", "preprocess_audio")
    workflow.add_edge("preprocess_audio", "transcribe")
    workflow.add_conditional_edges("transcribe", route_after_transcribe)
    workflow.add_edge("write_script", "narrate")
    workflow.add_edge("prepare_speech", "narrate")
    workflow.add_edge("narrate", "direct_sound")
    workflow.add_edge("direct_sound", "plan_animation")
    workflow.add_edge("plan_animation", "animate")
    workflow.add_edge("animate", END)
    workflow.add_edge("plan_scenes", "render")
    workflow.add_edge("storyboard", "generate_code")
    workflow.add_edge("generate_code", "validate")
    workflow.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "render": "render",
            "retry": "generate_code",
            "fail": "fail",
        },
    )
    workflow.add_edge("render", END)
    workflow.add_edge("fail", END)

    return workflow.compile()

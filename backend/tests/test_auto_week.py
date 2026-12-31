import json
import logging
import threading
from datetime import UTC, datetime, timedelta

import pytest
from helpers import NAMES, fake_run, settle, write_week

from app.core.errors import UserError
from app.services import auto_week
from app.services.auto_week import AutoWeek
from app.services.drive_folder import WEEK_FILE

WEDNESDAY = datetime(2026, 12, 30, 12, tzinfo=UTC)
NEXT_WEEK = WEDNESDAY + timedelta(days=7)


@pytest.fixture
def auto(client, folder, monkeypatch):
    monkeypatch.setenv("PRODUCAO_AUTOMATICA", "1")
    fake_run(monkeypatch)
    return AutoWeek(client.app.state.queue)


def ticks(auto, now, count=2):
    for index in range(count):
        auto.tick(now + timedelta(minutes=10 * index))


def titles(client):
    return [job["title"] for job in sorted(settle(client), key=lambda job: job["created_at"])]


def test_starts_on_the_second_equal_reading(client, auto):
    auto.tick(WEDNESDAY)
    assert client.get("/api/jobs").json() == []
    auto.tick(WEDNESDAY)
    assert titles(client) == [f"Roteiro {name}" for name in NAMES[:7]]


def test_changing_file_waits(client, auto, folder):
    for name in NAMES:
        write_week(folder, [name])
        auto.tick(WEDNESDAY)
    assert client.get("/api/jobs").json() == []


def test_one_batch_per_week(client, auto, folder):
    ticks(auto, WEDNESDAY)
    settle(client)
    write_week(folder, [f"novo {name}" for name in NAMES])
    ticks(auto, WEDNESDAY + timedelta(days=1), 3)
    assert len(settle(client)) == 7
    ticks(auto, datetime(2027, 1, 4, 12, tzinfo=UTC))
    assert len(settle(client)) == 14


def test_same_content_never_repeats(client, auto):
    ticks(auto, WEDNESDAY)
    settle(client)
    ticks(AutoWeek(client.app.state.queue), NEXT_WEEK, 3)
    assert len(settle(client)) == 7


def test_manual_batch_counts(client, auto, monkeypatch):
    keys = [script["key"] for script in client.get("/api/week").json()["scripts"]][:7]
    assert client.post("/api/week", json={"keys": keys}).status_code == 202
    settle(client)
    ticks(auto, datetime.now(UTC), 3)
    assert len(settle(client)) == 7


def test_uses_the_first_seven_valid(client, auto, folder):
    write_week(folder, ["um", "24/7", *NAMES[2:]])
    ticks(auto, WEDNESDAY)
    assert titles(client) == [f"Roteiro {name}" for name in [NAMES[0], *NAMES[2:8]]]


def test_waits_for_the_running_batch(client, auto, folder, monkeypatch):
    release = threading.Event()
    fake_run(monkeypatch, lambda job_dir, on_step: release.wait(5))
    ticks(auto, WEDNESDAY)
    write_week(folder, ["novo"])
    ticks(auto, NEXT_WEEK)
    assert len(client.get("/api/jobs").json()) == 7
    release.set()
    settle(client)
    auto.tick(NEXT_WEEK)
    assert len(settle(client)) == 8


def test_off_by_default(client, auto, monkeypatch):
    for value in ("", "0", "sim"):
        monkeypatch.setenv("PRODUCAO_AUTOMATICA", value)
        assert not auto_week.is_enabled()
        assert client.get("/api/week").json()["notice"] is None


def test_folder_offline_then_back(client, auto, monkeypatch):
    auto.tick(WEDNESDAY)
    monkeypatch.setattr("os.path.ismount", lambda target: False)
    auto.tick(WEDNESDAY)
    monkeypatch.setattr("os.path.ismount", lambda target: True)
    ticks(auto, WEDNESDAY)
    assert len(settle(client)) == 7


def test_unexpected_error_keeps_the_thread(client, auto, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    read, answers = auto_week.read_scripts, [ValueError("Fala do roteiro secreta")]

    def broken(content):
        if answers:
            raise answers.pop()
        return read(content)

    monkeypatch.setattr(auto_week, "read_scripts", broken)
    ticks(auto, WEDNESDAY)
    assert "ValueError" in caplog.text and "secreta" not in caplog.text
    auto.tick(WEDNESDAY)
    assert len(settle(client)) == 7


@pytest.mark.parametrize("before", [None, {"week": "2026-W01", "digest": "antigo"}])
def test_archive_failure_allows_another_try(client, auto, monkeypatch, root, before):
    record = root / "jobs" / "semana.json"
    if before:
        record.parent.mkdir()
        record.write_text(json.dumps(before), encoding="utf-8")
    queue, submit = client.app.state.queue, client.app.state.queue.submit_week

    def offline(scripts):
        assert json.loads(record.read_text(encoding="utf-8"))["week"] == "2026-W53"
        raise UserError("A pasta não está disponível.")

    monkeypatch.setattr(queue, "submit_week", offline)
    ticks(auto, WEDNESDAY)
    assert (json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None) == before
    monkeypatch.setattr(queue, "submit_week", submit)
    auto.tick(WEDNESDAY)
    assert len(settle(client)) == 7


def test_missing_voice_waits(client, auto, root):
    (root / "voices" / "default" / "timbre.safetensors").unlink()
    ticks(auto, WEDNESDAY)
    assert client.get("/api/jobs").json() == [] and not (root / "jobs" / "semana.json").exists()


def test_week_turns_on_monday_in_brazil(client, auto, folder):
    ticks(auto, WEDNESDAY)
    settle(client)
    write_week(folder, ["novo"])
    ticks(auto, datetime(2027, 1, 4, 2, tzinfo=UTC), 1)
    auto.tick(datetime(2027, 1, 4, 2, 30, tzinfo=UTC))
    assert len(settle(client)) == 7
    auto.tick(datetime(2027, 1, 4, 3, tzinfo=UTC))
    assert len(settle(client)) == 8


def test_notices(client, auto, folder, root):
    content = (folder / WEEK_FILE).read_text(encoding="utf-8")
    jobs_dir = root / "jobs"
    assert "Produção automática ligada" in client.get("/api/week").json()["notice"]
    auto_week.record_week(jobs_dir, content, WEDNESDAY)
    assert auto_week.week_notice(jobs_dir, content, WEDNESDAY) is None
    assert "mudou depois da produção" in auto_week.week_notice(jobs_dir, content + "x", WEDNESDAY)
    assert auto_week.week_notice(jobs_dir, content, NEXT_WEEK) is None
    assert "Produção automática ligada" in auto_week.week_notice(jobs_dir, content + "x", NEXT_WEEK)


def test_thread_runs_and_stops(client, auto, monkeypatch):
    ran = threading.Event()
    monkeypatch.setattr(auto, "tick", lambda now: ran.set())
    auto.start()
    assert ran.wait(2)
    auto.stop()
    auto._thread.join(2)
    assert not auto._thread.is_alive()


def test_old_content_never_comes_back(client, auto, folder):
    for index, names in enumerate((["um"], ["dois"], ["um"])):
        write_week(folder, names)
        ticks(auto, WEDNESDAY + timedelta(days=7 * index))
        settle(client)
    assert titles(client) == ["Roteiro um", "Roteiro dois"]


def test_tick_saves_what_missed_the_folder(client, auto, monkeypatch):
    saved = []
    monkeypatch.setattr(client.app.state.queue, "save_pending", lambda: saved.append(1))
    auto.tick(WEDNESDAY)
    assert saved == [1]


def test_record_and_jobs_change_together(client, auto, folder):
    """Enquanto a página grava registro e jobs, a vigia espera, e vice-versa."""
    auto.tick(WEDNESDAY)
    queue = client.app.state.queue
    watcher = threading.Thread(target=auto.tick, args=(WEDNESDAY,))
    with queue.lock:
        watcher.start()
        watcher.join(0.3)
        assert watcher.is_alive() and not (queue.jobs_dir / "semana.json").exists()
        content = (folder / WEEK_FILE).read_text(encoding="utf-8")
        auto_week.submit_recorded(queue, auto_week.read_scripts(content)[:7], content, WEDNESDAY)
    watcher.join(5)
    assert len(settle(client)) == 7

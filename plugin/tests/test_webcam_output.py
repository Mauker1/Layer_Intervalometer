# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam as an output: which way the picture comes, decided at every shot (0.7.0)."""

from __future__ import annotations

from pathlib import Path

import pytest
from layer_intervalometer import webcam_output, webcam_snapshot
from layer_intervalometer.webcam_nodes import WebcamNode
from layer_intervalometer.webcam_output import WebcamOutput
from layer_intervalometer.webcam_owner import WebcamOwner
from layer_intervalometer.webcam_pictures import WebcamPictures
from layer_intervalometer.webcam_snapshot import SnapshotError

FRAME = b"\xff\xd8the webcam's own frame"
SNAPSHOT = b"\xff\xd8a snapshot"
C920 = WebcamNode("/dev/video18", "HD Pro Webcam C920")


class Recorder:
    """What the webcam was asked: frames taken and snapshot addresses fetched."""

    def __init__(self, frame_answer: bytes | str = FRAME) -> None:
        self.frame_answer = frame_answer
        self.frames_asked: list[str] = []
        self.snapshots_asked: list[str] = []

    def take_frame(self, node: str) -> bytes | str:
        self.frames_asked.append(node)
        return self.frame_answer

    def fetch(self, snapshot_url: str, timeout_s: float = 5.0) -> bytes:
        self.snapshots_asked.append(snapshot_url)
        if "down" in snapshot_url:
            raise SnapshotError("snapshot-unreachable")
        return SNAPSHOT


@pytest.fixture(autouse=True)
def every_node_is_a_webcam(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webcam_output, "is_webcam", lambda node: True)


def an_output(
    tmp_path: Path,
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    chosen_url: str = "",
    nodes: list[WebcamNode] | None = None,
) -> WebcamOutput:
    monkeypatch.setattr(webcam_output, "fresh_snapshot_bytes", recorder.fetch)
    output = WebcamOutput(
        WebcamPictures(tmp_path, free_space_floor=0),
        lambda: chosen_url,
        lambda: ("cube.gcode", 1_796_000_000.0),
        take_frame=recorder.take_frame,
        find_nodes=lambda: [C920] if nodes is None else nodes,
    )
    output.look_if_due()
    return output


def test_a_free_webcam_gives_its_own_frame_kept_in_the_prints_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder = Recorder()
    output = an_output(tmp_path, recorder, monkeypatch)
    report, asked = output.fire(7, "layer 3 shot")
    assert (report["outputs"], asked) == ({"webcam": "ok"}, ["webcam"])
    assert recorder.frames_asked == ["/dev/video18"]
    folder = WebcamPictures.__module__ and output.folder_for("layer 3 shot")
    assert (tmp_path / folder / "00001.jpg").read_bytes() == FRAME


def test_a_busy_webcam_streamed_by_a_program_we_know_gives_its_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder = Recorder(frame_answer="busy")
    hw_accel = WebcamOwner("capture-v4l2-jpeg-mpp", "http://127.0.0.1/webcam2/snapshot.jpg")
    monkeypatch.setattr(webcam_output, "webcam_owner", lambda node: hw_accel)
    output = an_output(tmp_path, recorder, monkeypatch)
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "ok"}
    assert recorder.snapshots_asked == ["http://127.0.0.1/webcam2/snapshot.jpg"]
    assert (tmp_path / "test-shots" / "00001.jpg").read_bytes() == SNAPSHOT
    assert output.report()["owner"] == hw_accel.as_report()


def test_a_busy_webcam_streamed_by_another_program_is_a_miss_and_never_fought_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder = Recorder(frame_answer="busy")
    monkeypatch.setattr(webcam_output, "webcam_owner", lambda node: WebcamOwner("my-cam", None))
    output = an_output(tmp_path, recorder, monkeypatch)
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "webcam-busy"}
    assert recorder.frames_asked == ["/dev/video18"], "asked once, not again and again"
    assert output.report()["last_result"] == "webcam-busy"


def test_a_chosen_address_is_asked_and_the_webcam_is_not_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder = Recorder()
    output = an_output(tmp_path, recorder, monkeypatch, chosen_url="/webcam/?action=snapshot")
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "ok"}
    assert recorder.frames_asked == []
    assert recorder.snapshots_asked == ["/webcam/?action=snapshot"]


def test_a_chosen_address_that_does_not_answer_is_the_shots_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recorder = Recorder()
    output = an_output(tmp_path, recorder, monkeypatch, chosen_url="http://down.example/snap")
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "snapshot-unreachable"}


def test_no_webcam_and_no_address_is_a_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = an_output(tmp_path, Recorder(), monkeypatch, nodes=[])
    assert not output.available()
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "no-webcam"}


def test_a_full_disk_is_a_miss_of_its_own(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    output = an_output(tmp_path, Recorder(), monkeypatch)
    output.pictures.free_space_floor = 10**18
    report, _ = output.fire(1, "test shot")
    assert report["outputs"] == {"webcam": "disk-full"}


def test_each_occasion_has_its_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    output = an_output(tmp_path, Recorder(), monkeypatch)
    assert output.folder_for("test shot") == "test-shots"
    assert output.folder_for("timer shot").startswith("timer-")
    assert output.folder_for("layer 12 shot").endswith("-cube")
    output.current_print = lambda: None
    assert output.folder_for("last shot (complete)").startswith("timer-")


def test_a_snapshot_kept_is_the_moments_not_the_stale_first_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 0.7.2: Camera HW Accel's snapshot answered the first ask after a quiet spell with a picture
    # about two seconds old (The Engineer, 2026-12-14), so every parked picture showed the head
    # over the print. The output asks again and keeps the second answer.
    answers = iter([b"\xff\xd8two seconds old", b"\xff\xd8the head parked"])
    monkeypatch.setattr(webcam_snapshot, "snapshot_bytes", lambda url, timeout_s=5.0: next(answers))
    output = WebcamOutput(
        WebcamPictures(tmp_path, free_space_floor=0),
        lambda: "http://127.0.0.1/webcam2/snapshot.jpg",
        lambda: ("cube.gcode", 1_796_000_000.0),
        take_frame=Recorder().take_frame,
        find_nodes=lambda: [C920],
    )
    report, _ = output.fire(3, "layer 2 shot")
    assert report["outputs"] == {"webcam": "ok"}
    kept = tmp_path / output.folder_for("layer 2 shot") / "00001.jpg"
    assert kept.read_bytes() == b"\xff\xd8the head parked"


def test_a_program_we_know_still_streaming_is_asked_at_once_without_opening_the_webcam(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 0.7.3: the first shot opens the webcam to learn it is busy and who holds it; the next ones
    # go straight to that program's snapshot while it still holds the webcam, and open it again
    # once it has let go.
    recorder = Recorder(frame_answer="busy")
    hw_accel = WebcamOwner("capture-v4l2-jpeg-mpp", "http://127.0.0.1/webcam2/snapshot.jpg", 12649)
    monkeypatch.setattr(webcam_output, "webcam_owner", lambda node: hw_accel)
    holding = {"now": True}
    monkeypatch.setattr(webcam_output, "still_holds", lambda owner, node: holding["now"])
    output = an_output(tmp_path, recorder, monkeypatch)
    output.fire(1, "test shot")
    output.fire(2, "test shot")
    output.fire(3, "test shot")
    assert recorder.frames_asked == ["/dev/video18"]
    assert len(recorder.snapshots_asked) == 3
    assert output.report()["owner"] == hw_accel.as_report()
    holding["now"] = False
    output.fire(4, "test shot")
    assert recorder.frames_asked == ["/dev/video18", "/dev/video18"]


def test_how_long_the_picture_took_is_reported_and_a_miss_keeps_the_last_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 0.7.4: a camera Home Assistant reads from a stream answers after about 2.5 s, longer than
    # the park's default wait; the page compares the two.
    recorder = Recorder()
    output = an_output(tmp_path, recorder, monkeypatch)
    assert output.report()["last_answer_s"] is None
    clock = iter([100.0, 102.5])
    monkeypatch.setattr(webcam_output.time, "monotonic", lambda: next(clock))
    output.fire(1, "layer 1 shot")
    assert output.report()["last_answer_s"] == 2.5
    recorder.frame_answer = "no-frame"
    clock = iter([200.0])
    output.fire(2, "layer 2 shot")
    assert output.report()["last_answer_s"] == 2.5

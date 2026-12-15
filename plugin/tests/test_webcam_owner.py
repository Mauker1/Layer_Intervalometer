# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which program streams a busy webcam, and where its pictures can be had (0.7.0)."""

from __future__ import annotations

from pathlib import Path

from layer_intervalometer.webcam_owner import still_holds, webcam_owner


def a_process(proc: Path, pid: int, command: list[str], open_files: list[Path]) -> None:
    folder = proc / str(pid)
    (folder / "fd").mkdir(parents=True)
    (folder / "cmdline").write_bytes(b"\0".join(word.encode() for word in command) + b"\0")
    for number, open_file in enumerate(open_files):
        (folder / "fd" / str(number)).symlink_to(open_file)


def a_node(tmp_path: Path, name: str) -> Path:
    node = tmp_path / "dev" / name
    node.parent.mkdir(exist_ok=True)
    node.write_bytes(b"")
    return node


def test_camera_hw_accel_is_read_from_its_command_line(tmp_path: Path) -> None:
    # The Engineer, 2026-12-14: HW Accel's capture holds video18; its snapshot answered in 12 ms.
    webcam = a_node(tmp_path, "video18")
    proc = tmp_path / "proc"
    capture = "/userdata/bespok3d/usr/local/plugins/camera-hw-accel/bin/capture-v4l2-jpeg-mpp"
    a_process(proc, 12649, [capture, "--device", str(webcam), "--jpeg-sock", "/tmp/x"], [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None
    assert owner.as_report() == {
        "program": "capture-v4l2-jpeg-mpp",
        "snapshot_url": "http://127.0.0.1/webcam2/snapshot.jpg",
    }


def test_ustreamer_is_read_with_its_port_and_a_by_id_device(tmp_path: Path) -> None:
    # The Ender 2 Pro, 2026-12-14: crowsnest's ustreamer, its device named as /dev/video0; a by-id
    # link names the same device.
    webcam = a_node(tmp_path, "video0")
    by_id = tmp_path / "usb-046d_0825-video-index0"
    by_id.symlink_to(webcam)
    proc = tmp_path / "proc"
    ustreamer = "/home/pi/crowsnest/bin/ustreamer/src/ustreamer.bin"
    command = [ustreamer, "--host", "127.0.0.1", "-p", "8080", "-d", str(by_id), "-r", "640x480"]
    a_process(proc, 1119, command, [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None
    assert owner.snapshot_url == "http://127.0.0.1:8080/snapshot"


def test_a_ustreamer_listening_everywhere_is_asked_on_loopback(tmp_path: Path) -> None:
    webcam = a_node(tmp_path, "video0")
    proc = tmp_path / "proc"
    a_process(proc, 7, ["ustreamer", "--device=" + str(webcam), "--host=0.0.0.0"], [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None
    assert owner.snapshot_url == "http://127.0.0.1:8080/snapshot"


def test_the_program_we_know_is_preferred_to_one_that_only_sets_controls(tmp_path: Path) -> None:
    # Camera Controls keeps the webcam open beside HW Accel's capture.
    webcam = a_node(tmp_path, "video18")
    proc = tmp_path / "proc"
    controls = ["/usr/bin/python3", "/plugins/camera-controls/bin/control-v4l2.py", "--device"]
    a_process(proc, 20, [*controls, str(webcam)], [webcam])
    a_process(proc, 30, ["capture-v4l2-jpeg-mpp", "--device", str(webcam)], [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None
    assert owner.program == "capture-v4l2-jpeg-mpp"


def test_another_program_is_named_and_has_no_address(tmp_path: Path) -> None:
    webcam = a_node(tmp_path, "video18")
    proc = tmp_path / "proc"
    a_process(proc, 20, ["/usr/bin/python3", "/opt/my-stream.py", str(webcam)], [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None
    assert owner.as_report() == {"program": "my-stream.py", "snapshot_url": None}


def test_a_program_streaming_another_webcam_is_not_this_ones_owner(tmp_path: Path) -> None:
    ours = a_node(tmp_path, "video18")
    other = a_node(tmp_path, "video20")
    proc = tmp_path / "proc"
    a_process(proc, 30, ["capture-v4l2-jpeg-mpp", "--device", str(other)], [other])
    assert webcam_owner(str(ours), proc) is None


def test_the_owner_found_is_known_to_still_hold_the_webcam_until_it_lets_go(tmp_path: Path) -> None:
    # 0.7.3: a later shot checks the same process's open files instead of opening the webcam.
    webcam = a_node(tmp_path, "video18")
    other = a_node(tmp_path, "video19")
    proc = tmp_path / "proc"
    a_process(proc, 12649, ["capture-v4l2-jpeg-mpp", "--device", str(webcam)], [webcam])
    owner = webcam_owner(str(webcam), proc)
    assert owner is not None and owner.pid == 12649
    assert "pid" not in owner.as_report()
    assert still_holds(owner, str(webcam), proc)
    assert not still_holds(owner, str(other), proc)
    (proc / "12649" / "fd" / "0").unlink()
    assert not still_holds(owner, str(webcam), proc)

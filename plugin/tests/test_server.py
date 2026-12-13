# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The service over real HTTP, on a port the operating system picks."""

from __future__ import annotations

import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from http import HTTPStatus
from pathlib import Path
from typing import Any

import layer_intervalometer
import pytest
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore

# Straight to the service, whatever the environment says. A machine with HTTP_PROXY set would
# otherwise send these loopback requests to its proxy, and the suite would be testing that.
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# One fault as the history keeps it, traceback and all (0.0.27).
FAULT_SEEN = {
    "seen_at": 1_796_400_000.0,
    "board": "xiao-c3-carrier",
    "firmware": "0.6.1",
    "count": 1,
    "name": "OSError",
    "at_ms": 35120,
    "place": "firing cable",
    "trace": 'Traceback (most recent call last):\n  File "box_outputs.py", line 98\nOSError: 5\n',
}


class StandInBox:
    """What the box watch would report and answer, fixed, so routes are tested without a port."""

    def __init__(self) -> None:
        self.shot_answer: dict[str, Any] = {
            "outcome": "fired",
            "shot": 1,
            "outputs": {"bluetooth": "ok"},
        }
        self.shots_asked = 0
        self.forgets_asked = 0
        self.fault_asks = 0
        self.picture_asks = 0
        self.usb_camera: dict[str, Any] | None = None
        self.faults_answer: dict[str, Any] = {
            "outcome": "asked",
            "box_faults": {"count": 0, "name": None, "at_ms": None, "place": None},
            "faults": [FAULT_SEEN],
        }
        self.forget_answer: dict[str, Any] = {
            "outcome": "forgotten",
            "radio": {"bluetooth": "advertising", "paired": False, "name": "Layer shutter AB:CD"},
        }

    def snapshot(self) -> dict[str, Any]:
        snapshot: dict[str, Any] = {"box": {"state": "no-box"}, "serial_devices": []}
        return {**snapshot, "pinned_port": None, "usb_camera": self.usb_camera}

    def fire_test_shot(self) -> dict[str, Any]:
        self.shots_asked += 1
        return self.shot_answer

    def forget_phones(self) -> dict[str, Any]:
        self.forgets_asked += 1
        return self.forget_answer

    def ask_faults_now(self) -> dict[str, Any]:
        self.fault_asks += 1
        return self.faults_answer

    def fault_history(self) -> dict[str, Any]:
        return {"faults": [FAULT_SEEN], "kept_in_file": True, "problem": None}

    def fetch_picture(self) -> dict[str, Any]:
        self.picture_asks += 1
        return {"outcome": "saved"}


class StandInTimer:
    """What the free-running timer would report and answer, with the presses counted."""

    def __init__(self) -> None:
        self.running = False

    def snapshot(self) -> dict[str, Any]:
        return {"timer": self.report()}

    def report(self) -> dict[str, Any]:
        return {"running": self.running, "run": None}

    def start(self) -> dict[str, Any]:
        self.running = True
        return self.report()

    def stop(self) -> dict[str, Any]:
        self.running = False
        return self.report()


class StandInPrints:
    """What the print follower would report, fixed but for the print's state."""

    def __init__(self) -> None:
        self.state = "printing"

    def snapshot(self) -> dict[str, Any]:
        return {
            "moonraker": "ok",
            "detail": "",
            "print": {
                "state": self.state,
                "filename": "example-cube.gcode",
                "current_layer": 3,
                "total_layer": 150,
            },
            "prints": [],
        }


@pytest.fixture
def stand_in_box() -> StandInBox:
    return StandInBox()


@pytest.fixture
def settings_store() -> SettingsStore:
    return SettingsStore(None)


@pytest.fixture
def stand_in_timer() -> StandInTimer:
    return StandInTimer()


@pytest.fixture
def picture_directory(tmp_path: Path) -> Path:
    """The companion's folder, with both pictures kept (0.5.0)."""
    directory = tmp_path / "pictures"
    directory.mkdir()
    (directory / "thumbnail.jpg").write_bytes(b"\xff\xd8small")
    (directory / "picture.jpg").write_bytes(b"\xff\xd8whole")
    return directory


@pytest.fixture
def stand_in_prints() -> StandInPrints:
    return StandInPrints()


@pytest.fixture
def service_url(
    stand_in_box: StandInBox,
    settings_store: SettingsStore,
    stand_in_timer: StandInTimer,
    stand_in_prints: StandInPrints,
    picture_directory: Path,
) -> Iterator[str]:
    sources = RouteSources(stand_in_box, stand_in_prints, settings_store, stand_in_timer)
    server = layer_intervalometer.build_server("127.0.0.1", 0, sources, picture_directory)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_health_reports_the_service_and_its_version(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/health", timeout=5) as reply:
        health = json.loads(reply.read().decode("utf-8"))

    assert health == {
        "service": layer_intervalometer.SERVICE_NAME,
        "version": layer_intervalometer.SERVICE_VERSION,
        "status": "ok",
    }


def test_a_query_string_does_not_change_which_route_answers(service_url: str) -> None:
    # Fluidd and Mainsail append a cache-busting parameter to what they request.
    with DIRECT.open(f"{service_url}/health?cacheBust=12345", timeout=5) as reply:
        assert reply.status == HTTPStatus.OK


def test_the_page_is_served_at_the_root(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/", timeout=5) as reply:
        served_as = reply.headers.get("Content-Type", "")
        page = reply.read().decode("utf-8")

    assert served_as.startswith("text/html")
    assert layer_intervalometer.PAGE_TITLE in page


def test_nothing_the_service_serves_may_be_cached(service_url: str) -> None:
    # A refusal too: since 0.7.0 the webcam's routes answer 404 with nothing kept here.
    for path in layer_intervalometer.GET_ROUTES:
        try:
            with DIRECT.open(f"{service_url}{path}", timeout=5) as reply:
                assert reply.headers.get("Cache-Control") == "no-store", path
        except urllib.error.HTTPError as refused:
            assert refused.headers.get("Cache-Control") == "no-store", path


def test_an_unknown_path_is_refused_and_named(service_url: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/no-such-thing", timeout=5)

    assert refused.value.code == HTTPStatus.NOT_FOUND
    assert json.loads(refused.value.read().decode("utf-8"))["path"] == "/no-such-thing"


def test_a_route_is_matched_exactly_and_never_as_a_prefix(service_url: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/health/anything", timeout=5)

    assert refused.value.code == HTTPStatus.NOT_FOUND


def test_status_reports_what_the_box_watch_knows(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/status", timeout=5) as reply:
        status = json.loads(reply.read().decode("utf-8"))

    assert status["box"] == {"state": "no-box"}
    assert status["serial_devices"] == []


def test_status_reports_the_print_beside_the_box(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/status", timeout=5) as reply:
        status = json.loads(reply.read().decode("utf-8"))

    assert status["moonraker"] == "ok"
    assert status["print"]["current_layer"] == 3
    assert status["prints"] == []


def post(service_url: str, path: str, body: bytes, content_type: str) -> tuple[int, Any]:
    """POST and return the status and the JSON answer, whether the status is a success or not."""
    request = urllib.request.Request(
        f"{service_url}{path}", data=body, headers={"Content-Type": content_type}, method="POST"
    )
    try:
        with DIRECT.open(request, timeout=5) as reply:
            return reply.status, json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read().decode("utf-8"))


def test_a_test_shot_asks_the_box_once_and_answers_with_what_came_of_it(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, shot = post(service_url, "/test-shot", b"{}", "application/json")
    assert status == HTTPStatus.OK
    assert shot == stand_in_box.shot_answer
    assert stand_in_box.shots_asked == 1


@pytest.mark.parametrize(
    ("outcome", "expected_status"),
    [("no-box", HTTPStatus.CONFLICT), ("no-answer", HTTPStatus.GATEWAY_TIMEOUT)],
)
def test_a_shot_that_was_not_fired_is_not_answered_as_a_success(
    service_url: str, stand_in_box: StandInBox, outcome: str, expected_status: HTTPStatus
) -> None:
    stand_in_box.shot_answer = {"outcome": outcome}
    status, shot = post(service_url, "/test-shot", b"{}", "application/json")
    assert status == expected_status
    assert shot == {"outcome": outcome}


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        (b"shoot=1", "application/x-www-form-urlencoded"),
        (b"{}", "text/plain"),
        (b"", "application/json"),
        (b"[]", "application/json"),
        (b"{not json", "application/json"),
    ],
)
def test_a_test_shot_takes_a_json_object_and_nothing_else(
    service_url: str, stand_in_box: StandInBox, body: bytes, content_type: str
) -> None:
    # A page on another site can post a form or plain text here unasked, but never JSON.
    status, refusal = post(service_url, "/test-shot", body, content_type)
    assert status == HTTPStatus.BAD_REQUEST
    assert "error" in refusal
    assert stand_in_box.shots_asked == 0


def test_a_test_shot_cannot_be_asked_for_with_a_get(
    service_url: str, stand_in_box: StandInBox
) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/test-shot", timeout=5)
    assert refused.value.code == HTTPStatus.NOT_FOUND
    assert stand_in_box.shots_asked == 0


def get_json(service_url: str, path: str) -> Any:
    with DIRECT.open(f"{service_url}{path}", timeout=5) as reply:
        return json.loads(reply.read().decode("utf-8"))


def test_settings_are_read_with_whether_they_are_kept(service_url: str) -> None:
    answer = get_json(service_url, "/settings")
    assert answer["settings"]["take_pictures"] is False
    assert answer["kept_in_a_file"] is False
    assert answer["problem"] is None


def test_a_posted_change_is_applied_and_answered_with_the_settings_in_force(
    service_url: str, settings_store: SettingsStore
) -> None:
    change = b'{"take_pictures": true, "every_n_layers": 3}'
    status, answer = post(service_url, "/settings", change, "application/json")
    assert status == HTTPStatus.OK
    assert answer["settings"]["take_pictures"] is True
    assert answer["settings"]["every_n_layers"] == 3
    assert settings_store.current().every_n_layers == 3


def test_a_change_that_is_wrong_is_refused_and_changes_nothing(
    service_url: str, settings_store: SettingsStore
) -> None:
    change = b'{"take_pictures": true, "every_n_layers": 0}'
    status, refusal = post(service_url, "/settings", change, "application/json")
    assert status == HTTPStatus.BAD_REQUEST
    assert "every_n_layers" in refusal["error"]
    assert settings_store.current().take_pictures is False


def test_settings_take_a_json_object_and_nothing_else(
    service_url: str, settings_store: SettingsStore
) -> None:
    status, _refusal = post(
        service_url, "/settings", b"take_pictures=true", "application/x-www-form-urlencoded"
    )
    assert status == HTTPStatus.BAD_REQUEST
    assert settings_store.current().take_pictures is False


def test_the_timer_is_started_and_stopped_by_post_and_reported_in_the_status(
    service_url: str, stand_in_timer: StandInTimer
) -> None:
    status, answer = post(service_url, "/timer/start", b"{}", "application/json")
    assert status == HTTPStatus.OK
    assert answer["running"] is True
    assert get_json(service_url, "/status")["timer"]["running"] is True
    _status, answer = post(service_url, "/timer/stop", b"{}", "application/json")
    assert answer["running"] is False
    assert stand_in_timer.running is False


def test_the_timer_cannot_be_started_by_a_form_or_a_get(
    service_url: str, stand_in_timer: StandInTimer
) -> None:
    status, _refusal = post(service_url, "/timer/start", b"go=1", "text/plain")
    assert status == HTTPStatus.BAD_REQUEST
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/timer/start", timeout=5)
    assert refused.value.code == HTTPStatus.NOT_FOUND
    assert stand_in_timer.running is False


def test_nothing_that_only_reads_can_be_posted_to(service_url: str) -> None:
    status, refusal = post(service_url, "/status", b"{}", "application/json")
    assert status == HTTPStatus.NOT_FOUND
    assert refusal["path"] == "/status"


def test_a_refused_post_leaves_the_connection_fit_for_the_next_request(service_url: str) -> None:
    # Kept alive, a connection whose POST body was left unread parses that body as the start of
    # the next request. The body is read off first, refused or not.
    connection = http.client.HTTPConnection(service_url.removeprefix("http://"), timeout=5)
    try:
        connection.request(
            "POST", "/test-shot", body=b"shoot=1", headers={"Content-Type": "text/plain"}
        )
        refused = connection.getresponse()
        refused.read()
        assert refused.status == HTTPStatus.BAD_REQUEST
        connection.request("GET", "/health")
        reply = connection.getresponse()
        assert reply.status == HTTPStatus.OK
        assert json.loads(reply.read().decode("utf-8"))["status"] == "ok"
    finally:
        connection.close()


def test_a_content_length_that_is_not_a_number_is_refused_not_a_crash(service_url: str) -> None:
    connection = http.client.HTTPConnection(service_url.removeprefix("http://"), timeout=5)
    try:
        connection.putrequest("POST", "/test-shot")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", "two")
        connection.endheaders()
        assert connection.getresponse().status == HTTPStatus.BAD_REQUEST
    finally:
        connection.close()


def test_forgetting_phones_asks_the_box_once_and_answers_with_its_radio(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, answer = post(service_url, "/box/forget-phones", b"{}", "application/json")
    assert status == HTTPStatus.OK
    assert answer == stand_in_box.forget_answer
    assert stand_in_box.forgets_asked == 1


@pytest.mark.parametrize("outcome", ["no-box", "not-supported"])
def test_a_box_that_could_not_forget_is_not_answered_as_a_success(
    service_url: str, stand_in_box: StandInBox, outcome: str
) -> None:
    stand_in_box.forget_answer = {"outcome": outcome}
    status, answer = post(service_url, "/box/forget-phones", b"{}", "application/json")
    assert status == HTTPStatus.CONFLICT
    assert answer == {"outcome": outcome}


def test_forgetting_phones_cannot_be_asked_for_by_a_form(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, _answer = post(
        service_url, "/box/forget-phones", b"x=1", "application/x-www-form-urlencoded"
    )
    assert status == HTTPStatus.BAD_REQUEST
    assert stand_in_box.forgets_asked == 0


def test_the_fault_history_is_read_with_its_tracebacks(service_url: str) -> None:
    # 0.0.27: in place of reading faults.txt off the box with mpremote.
    history = get_json(service_url, "/box/faults")
    assert history["faults"] == [FAULT_SEEN]
    assert history["faults"][0]["trace"].endswith("OSError: 5\n")


def test_asking_the_box_for_its_faults_now_asks_once_and_answers_with_the_history(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, answer = post(service_url, "/box/faults/ask", b"{}", "application/json")
    assert status == HTTPStatus.OK
    assert answer == stand_in_box.faults_answer
    assert stand_in_box.fault_asks == 1


def test_asking_with_no_box_is_not_answered_as_a_success(
    service_url: str, stand_in_box: StandInBox
) -> None:
    stand_in_box.faults_answer = {"outcome": "no-box", "faults": []}
    status, _answer = post(service_url, "/box/faults/ask", b"{}", "application/json")
    assert status == HTTPStatus.CONFLICT


def test_asking_for_faults_cannot_be_done_by_a_form(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, _answer = post(
        service_url, "/box/faults/ask", b"x=1", "application/x-www-form-urlencoded"
    )
    assert status == HTTPStatus.BAD_REQUEST
    assert stand_in_box.fault_asks == 0


def post_empty(url: str) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(
        url, data=b"{}", headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with DIRECT.open(request, timeout=5) as reply:
            return reply.status, json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read().decode("utf-8"))


def test_the_kept_pictures_are_served_as_jpegs(service_url: str) -> None:
    # 0.5.0 (his call, 2026-12-10): the latest picture from a camera on USB.
    for path, body in (("thumbnail", b"\xff\xd8small"), ("picture", b"\xff\xd8whole")):
        with DIRECT.open(f"{service_url}/latest-picture/{path}.jpg", timeout=5) as reply:
            assert reply.headers.get("Content-Type") == "image/jpeg"
            assert reply.read() == body


def test_a_picture_not_kept_is_not_found(service_url: str, picture_directory: Path) -> None:
    (picture_directory / "picture.jpg").unlink()
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/latest-picture/picture.jpg", timeout=5)
    assert refused.value.code == HTTPStatus.NOT_FOUND


def test_the_whole_picture_is_not_asked_for_during_a_print(
    service_url: str, stand_in_box: StandInBox
) -> None:
    status, answer = post_empty(f"{service_url}/latest-picture/fetch")
    assert (status, answer) == (HTTPStatus.CONFLICT, {"outcome": "printing"})
    assert stand_in_box.picture_asks == 0


def test_the_whole_picture_is_asked_for_between_prints(
    service_url: str, stand_in_box: StandInBox, stand_in_prints: StandInPrints
) -> None:
    stand_in_prints.state = "complete"
    status, answer = post_empty(f"{service_url}/latest-picture/fetch")
    assert (status, answer) == (HTTPStatus.OK, {"outcome": "saved"})
    assert stand_in_box.picture_asks == 1


def test_status_carries_the_kept_pictures_once_a_camera_on_usb_is_found(
    service_url: str, stand_in_box: StandInBox
) -> None:
    stand_in_box.usb_camera = {"state": "found", "board": "usb-camera"}
    with DIRECT.open(f"{service_url}/status", timeout=5) as reply:
        status = json.loads(reply.read().decode("utf-8"))
    assert status["latest_picture"] == {}  # the fixture's folder has no latest.json


def test_status_says_nothing_of_pictures_without_a_camera_on_usb(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/status", timeout=5) as reply:
        status = json.loads(reply.read().decode("utf-8"))
    assert "latest_picture" not in status


def test_the_print_card_is_cleared_as_of_the_printers_clock(
    service_url: str, settings_store: SettingsStore
) -> None:
    assert get_json(service_url, "/status")["print_card_cleared_at"] == 0.0
    before = time.time()
    status, cleared = post(service_url, "/print-card/clear", b"{}", "application/json")
    assert status == HTTPStatus.OK
    assert before - 1 <= cleared["print_card_cleared_at"] <= time.time() + 1
    assert settings_store.current().print_card_cleared_at == cleared["print_card_cleared_at"]
    assert get_json(service_url, "/status")["print_card_cleared_at"] == cleared[
        "print_card_cleared_at"
    ]


def test_a_test_shot_clears_the_print_card_before_it_fires(
    service_url: str, settings_store: SettingsStore, stand_in_box: StandInBox
) -> None:
    before = time.time()
    post(service_url, "/test-shot", b"{}", "application/json")
    assert settings_store.current().print_card_cleared_at >= before - 1
    assert stand_in_box.shots_asked == 1

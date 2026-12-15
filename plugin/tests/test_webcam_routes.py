# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam's routes over real HTTP: the latest picture, the zip, deleting a folder (0.7.0)."""

from __future__ import annotations

import io
import json
import threading
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterator
from pathlib import Path

import layer_intervalometer
import pytest
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore
from layer_intervalometer.webcam_pictures import WebcamPictures
from test_server import DIRECT, StandInBox, StandInPrints, StandInTimer

PICTURE = b"\xff\xd8a webcam picture\xff\xd9"
# Nothing listens here: the webcam list is asked of a Moonraker that does not answer.
SILENT_MOONRAKER = "http://127.0.0.1:9"


@pytest.fixture
def prints() -> StandInPrints:
    return StandInPrints()


@pytest.fixture
def pictures(tmp_path: Path) -> WebcamPictures:
    kept = WebcamPictures(tmp_path / "webcam", free_space_floor=0)
    kept.keep("2026-12-14-0103-cube", 1, PICTURE)
    kept.keep("2026-12-14-0103-cube", 2, PICTURE)
    return kept


@pytest.fixture
def service_url(prints: StandInPrints, pictures: WebcamPictures) -> Iterator[str]:
    sources = RouteSources(
        StandInBox(), prints, SettingsStore(None), StandInTimer(), pictures, SILENT_MOONRAKER
    )
    server = layer_intervalometer.build_server("127.0.0.1", 0, sources)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def post_delete(service_url: str, folder: str) -> tuple[int, dict[str, object]]:
    request = urllib.request.Request(
        f"{service_url}/webcam/delete",
        data=json.dumps({"folder": folder}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with DIRECT.open(request, timeout=5) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read())


def test_the_latest_picture_is_served(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/webcam/latest.jpg", timeout=5) as reply:
        assert reply.headers["Content-Type"] == "image/jpeg"
        assert reply.read() == PICTURE


def test_a_folder_is_downloaded_as_a_zip_of_its_pictures(service_url: str) -> None:
    address = f"{service_url}/webcam/download?folder=2026-12-14-0103-cube"
    with DIRECT.open(address, timeout=5) as reply:
        assert reply.headers["Content-Type"] == "application/zip"
        assert 'filename="2026-12-14-0103-cube.zip"' in reply.headers["Content-Disposition"]
        body = reply.read()
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert archive.namelist() == [
            "2026-12-14-0103-cube/00001.jpg",
            "2026-12-14-0103-cube/00002.jpg",
        ]


def test_a_folder_not_listed_is_never_downloaded(service_url: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/webcam/download?folder=..%2F..%2Fetc", timeout=5)
    assert refused.value.code == 404


def test_a_folder_is_deleted_between_prints_and_never_during_one(
    service_url: str, prints: StandInPrints, pictures: WebcamPictures
) -> None:
    prints.state = "printing"
    assert post_delete(service_url, "2026-12-14-0103-cube") == (409, {"outcome": "printing"})
    prints.state = "standby"
    status, answer = post_delete(service_url, "2026-12-14-0103-cube")
    assert (status, answer) == (200, {"outcome": "deleted", "folders": []})
    assert pictures.folders() == []
    assert post_delete(service_url, "2026-12-14-0103-cube")[0] == 404


def test_the_snapshot_list_says_nothing_when_moonraker_does_not_answer(service_url: str) -> None:
    with DIRECT.open(f"{service_url}/webcam/sources", timeout=10) as reply:
        assert json.loads(reply.read()) == {"sources": None}


def test_a_folders_pictures_are_listed_by_name_in_the_order_taken(service_url: str) -> None:
    address = f"{service_url}/webcam/pictures?folder=2026-12-14-0103-cube"
    with DIRECT.open(address, timeout=5) as reply:
        assert json.loads(reply.read()) == {
            "folder": "2026-12-14-0103-cube",
            "pictures": ["00001.jpg", "00002.jpg"],
        }


def test_one_picture_of_a_folder_is_served_as_a_jpeg(service_url: str) -> None:
    address = f"{service_url}/webcam/picture?folder=2026-12-14-0103-cube&file=00002.jpg"
    with DIRECT.open(address, timeout=5) as reply:
        assert reply.headers["Content-Type"] == "image/jpeg"
        assert reply.read() == PICTURE


@pytest.mark.parametrize(
    "query",
    [
        "folder=..%2F..%2Fetc&file=passwd",
        "folder=2026-12-14-0103-cube&file=..%2F..%2F..%2Fetc%2Fpasswd",
        "folder=2026-12-14-0103-cube&file=.00003.jpg.part",
        "folder=2026-12-14-0103-cube&file=00009.jpg",
        "folder=2026-12-14-0103-cube",
    ],
)
def test_a_picture_not_listed_in_a_listed_folder_is_never_served(
    service_url: str, query: str
) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/webcam/picture?{query}", timeout=5)
    assert refused.value.code == 404


def test_the_pictures_of_a_folder_not_listed_are_never_listed(service_url: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as refused:
        DIRECT.open(f"{service_url}/webcam/pictures?folder=..%2F..%2Fetc", timeout=5)
    assert refused.value.code == 404


def post_delete_all(service_url: str) -> tuple[int, dict[str, object]]:
    request = urllib.request.Request(
        f"{service_url}/webcam/delete-all",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with DIRECT.open(request, timeout=5) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as refused:
        return refused.code, json.loads(refused.read())


def test_every_folder_is_deleted_between_prints_and_never_during_one(
    service_url: str, prints: StandInPrints, pictures: WebcamPictures
) -> None:
    pictures.keep("test-shots", 3, PICTURE)
    prints.state = "paused"
    assert post_delete_all(service_url) == (409, {"outcome": "printing"})
    assert len(pictures.folders()) == 2
    prints.state = "complete"
    assert post_delete_all(service_url) == (
        200,
        {"outcome": "deleted", "deleted": 2, "folders": []},
    )
    assert pictures.folders() == []

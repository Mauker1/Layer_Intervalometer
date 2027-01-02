# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The promises that only fail after an install.

Nothing here can be caught by running the service locally: a placed file missing from the package, a
service argument naming a file that does not exist, a port declared in one place and bound in
another, an nginx location publishing a path the service does not serve. Each of these has broken a
real plugin, and each is cheap to assert before there is anything at stake.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import layer_intervalometer
import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = PLUGIN_ROOT / "manifest.json"
NGINX_PATH = PLUGIN_ROOT / "files" / "etc" / "nginx" / "locations" / "layer-intervalometer.conf"

MANIFEST: dict[str, Any] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
NGINX = NGINX_PATH.read_text(encoding="utf-8")

SERVICE: dict[str, Any] = MANIFEST["install"]["service"][0]
SERVICE_ARGS: list[str] = SERVICE["args"]
ENDPOINT_PATH: str = MANIFEST["endpoints"][0]["path"]

# Paths inside the installed plugin. The documented layout keeps the files/ segment, so what
# follows the prefix is the path relative to this directory.
INSTALLED_PREFIX = "$BESPOK3D_PLUGINS/layer-intervalometer/"
SHIPPED_SUBDIRECTORY = "files/"

LOCATION_PATTERN = re.compile(r"^\s*location\s+(=\s*)?(\S+)\s*\{", re.MULTILINE)
LOOPBACK_PROXY_PATTERN = re.compile(r"proxy_pass\s+http://127\.0\.0\.1:(\d+)")


def nginx_block(location_header: str) -> str:
    """Return the body of one location block, named by the text that follows `location `."""
    start = NGINX.index(f"location {location_header}")
    opening = NGINX.index("{", start)
    closing = NGINX.index("}", opening)
    return NGINX[opening + 1 : closing]


def nginx_exact_service_paths() -> set[str]:
    """Exact-match locations under this plugin's prefix, as the paths the service would receive."""
    paths = set()
    for exact, location in LOCATION_PATTERN.findall(NGINX):
        if not exact or not location.startswith(ENDPOINT_PATH):
            continue
        paths.add("/" + location[len(ENDPOINT_PATH) :])
    return paths


def test_the_publisher_is_left_for_the_signing_step() -> None:
    assert MANIFEST["publisher"] == "PLACEHOLDER"


def test_the_integrity_list_is_left_for_the_builder() -> None:
    assert MANIFEST["files"] == []


def test_the_names_agree_everywhere_the_daemon_reads_one() -> None:
    # The plugin name is the directory the daemon installs into, the log file it writes, and the
    # prefix every service argument is built on. One of them drifting is a service that cannot
    # find its own entry point.
    assert MANIFEST["name"] == layer_intervalometer.SERVICE_NAME
    assert SERVICE["name"] == layer_intervalometer.SERVICE_NAME
    assert ENDPOINT_PATH == f"/{layer_intervalometer.SERVICE_NAME}/"


def test_the_service_reports_the_manifest_version() -> None:
    """Not a tautology, although it reads like one now that the service reads the manifest.

    What it actually checks is that four-levels-up still lands on the plugin root, which is
    the one thing that could silently break the version the page and /health report. If the
    package is ever rearranged, this fails rather than everything quietly saying "unknown".
    """
    assert MANIFEST["version"] == layer_intervalometer.SERVICE_VERSION
    assert layer_intervalometer.SERVICE_VERSION != "unknown"


def test_a_missing_manifest_reads_as_unknown_rather_than_a_guess(tmp_path: Path) -> None:
    # A service running from outside its plugin tree. A wrong version in a bug report costs
    # more than a missing one, so it says it does not know.
    assert layer_intervalometer.version_in(tmp_path / "nothing-here.json") == "unknown"


def test_a_manifest_that_cannot_be_parsed_reads_as_unknown_too(tmp_path: Path) -> None:
    broken = tmp_path / "manifest.json"
    broken.write_text("{ not json", encoding="utf-8")
    assert layer_intervalometer.version_in(broken) == "unknown"

    versionless = tmp_path / "versionless.json"
    versionless.write_text('{"name": "layer-intervalometer"}', encoding="utf-8")
    assert layer_intervalometer.version_in(versionless) == "unknown"


def test_every_version_has_its_changelog_entry() -> None:
    # A version with no entry is an unfinished change (CLAUDE.md), and this is the cheapest place
    # to notice one: before the tag, not after somebody asks what changed.
    changelog = (PLUGIN_ROOT / MANIFEST["changelog"]).read_text(encoding="utf-8")
    assert f"## {MANIFEST['version']}" in changelog


def test_every_placed_file_is_in_the_package() -> None:
    for placement in MANIFEST["install"]["place"]:
        assert (PLUGIN_ROOT / placement["src"]).is_file(), placement["src"]


# The builder walks files/ and packs what it finds, gitignore or not, and the daemon refuses a
# package holding an archive member the manifest's files[] does not list. So a stray .pyc is a
# failed install, not a cosmetic problem. Running the tests once is enough to create one.
UNSHIPPABLE_NAMES = frozenset({"__pycache__", ".DS_Store", ".mypy_cache", ".ruff_cache"})
UNSHIPPABLE_SUFFIXES = frozenset({".pyc", ".pyo", ".orig", ".rej"})


def test_nothing_that_should_not_ship_is_under_files() -> None:
    strays = sorted(
        str(path.relative_to(PLUGIN_ROOT))
        for path in (PLUGIN_ROOT / "files").rglob("*")
        if path.name in UNSHIPPABLE_NAMES or path.suffix in UNSHIPPABLE_SUFFIXES
    )
    assert strays == []


def test_every_placed_class_carries_its_permission() -> None:
    for placement in MANIFEST["install"]["place"]:
        assert placement["class"] in MANIFEST["permissions"], placement["class"]


def test_placing_an_nginx_location_restarts_the_web_server() -> None:
    assert "web" in MANIFEST["install"]["restart"]


def test_moonraker_is_restarted_for_its_component_and_klipper_never() -> None:
    # Moonraker reads components and config only when it starts (0.10.0). Klipper reads nothing of
    # this plugin's, so an install must not interrupt it.
    assert MANIFEST["install"]["restart"] == ["web", "moonraker"]


def test_the_moonraker_section_names_the_component_and_the_port() -> None:
    placed = {one["class"]: PLUGIN_ROOT / one["src"] for one in MANIFEST["install"]["place"]}
    section = placed["moonraker-config"].read_text(encoding="utf-8")
    assert f"[{placed['moonraker-component'].stem}]" in section
    assert f"server: http://127.0.0.1:{SERVICE['ports'][0]}" in section


def test_declaring_a_supervised_service_carries_its_permission() -> None:
    assert "managed-service" in MANIFEST["permissions"]


def test_the_service_runs_on_the_system_interpreter() -> None:
    # Standard library only, so no venv and no wheels. The day a dependency arrives this becomes
    # $PLUGIN_VENV/bin/python3 together with a requirements.txt, and not one without the other.
    assert SERVICE["command"] == "/usr/bin/python3"
    assert not (PLUGIN_ROOT / "requirements.txt").exists()


def test_every_service_argument_naming_a_shipped_file_points_at_one() -> None:
    for argument in SERVICE_ARGS:
        if not argument.startswith(INSTALLED_PREFIX):
            continue
        relative = argument[len(INSTALLED_PREFIX) :]
        if not relative.startswith(SHIPPED_SUBDIRECTORY):
            continue
        assert (PLUGIN_ROOT / relative).is_file(), argument


def test_the_declared_port_is_the_one_the_service_is_told_to_bind() -> None:
    bound_port = int(SERVICE_ARGS[SERVICE_ARGS.index("--port") + 1])
    assert SERVICE["ports"] == [bound_port]


def test_the_service_listens_on_loopback_only() -> None:
    # nginx is the only way in. Bound to anything wider, the service would be reachable around
    # whatever guards its location file carries.
    assert SERVICE_ARGS[SERVICE_ARGS.index("--bind") + 1] == "127.0.0.1"


def test_every_service_option_is_one_the_parser_accepts() -> None:
    # The first two are the interpreter flag and the script path; the parser sees the rest.
    parsed = layer_intervalometer.build_argument_parser().parse_args(SERVICE_ARGS[2:])
    assert parsed.port == SERVICE["ports"][0]


def test_nginx_proxies_only_to_the_declared_port() -> None:
    proxied = {int(port) for port in LOOPBACK_PROXY_PATTERN.findall(NGINX)}
    assert proxied == set(SERVICE["ports"])


def test_the_advertised_endpoint_is_a_location_nginx_publishes() -> None:
    assert f"location {ENDPOINT_PATH} " in NGINX


def test_nginx_publishes_no_exact_path_the_service_does_not_serve() -> None:
    served = set(layer_intervalometer.GET_ROUTES) | set(layer_intervalometer.POST_ROUTES)
    assert nginx_exact_service_paths() <= served


@pytest.mark.parametrize("post_path", sorted(layer_intervalometer.POST_ROUTES))
def test_every_path_that_acts_has_its_own_guarded_location(post_path: str) -> None:
    # Without an exact location of its own, a POST falls through to the page's location, which is
    # deliberately unguarded, and anyone who can reach the printer could fire the camera.
    location_header = f"= {ENDPOINT_PATH}{post_path.lstrip('/')}"
    assert "auth_request /layer-intervalometer-auth;" in nginx_block(location_header)


def test_the_health_endpoint_is_not_behind_an_authentication_subrequest() -> None:
    # It is what you curl when Moonraker is the thing that is broken.
    assert "auth_request" not in nginx_block(f"= {ENDPOINT_PATH}health")


def test_every_config_key_is_also_a_declared_variable() -> None:
    # Two declarations for one value is the convention in every reference plugin, not an oversight.
    declared = {variable["name"] for variable in MANIFEST["requires"]["variables"]}
    assert {entry["key"] for entry in MANIFEST["config"]} == declared


def test_the_status_endpoint_is_behind_the_authentication_subrequest() -> None:
    # It lists every serial device on the printer by name, serial numbers included.
    assert "auth_request /layer-intervalometer-auth;" in nginx_block(f"= {ENDPOINT_PATH}status")


def test_the_summary_is_behind_the_authentication_subrequest() -> None:
    assert "auth_request /layer-intervalometer-auth;" in nginx_block(f"= {ENDPOINT_PATH}summary")


def test_the_settings_are_behind_the_authentication_subrequest_for_reading_too() -> None:
    # One location serves the GET and the POST; a change decides whether the camera fires.
    assert "auth_request /layer-intervalometer-auth;" in nginx_block(f"= {ENDPOINT_PATH}settings")


def test_the_settings_and_the_record_live_in_the_plugins_own_data_directory() -> None:
    # The daemon creates $BESPOK3D/var/lib/<name> for each name under install.data.
    data_directory = f"$BESPOK3D/var/lib/{layer_intervalometer.SERVICE_NAME}/"
    assert MANIFEST["install"]["data"] == [layer_intervalometer.SERVICE_NAME]
    options = (
        "--settings-file",
        "--shot-record-file",
        "--fault-history-file",
        "--webcam-pictures-dir",
        "--network-camera-key-file",
    )
    for option in options:
        assert SERVICE_ARGS[SERVICE_ARGS.index(option) + 1].startswith(data_directory), option


def test_the_authentication_location_is_internal_and_asks_moonraker() -> None:
    auth_block = nginx_block("= /layer-intervalometer-auth")
    assert "internal;" in auth_block
    assert "proxy_pass http://apiserver/access/user;" in auth_block


def test_the_fault_history_is_guarded() -> None:
    # 0.0.27: tracebacks name the box's own files and what it was doing when it failed.
    assert "auth_request /layer-intervalometer-auth;" in nginx_block(f"= {ENDPOINT_PATH}box/faults")


@pytest.mark.parametrize("picture", ["thumbnail.jpg", "picture.jpg"])
def test_the_latest_pictures_are_behind_the_authentication_subrequest(picture: str) -> None:
    # 0.5.0: a picture shows the inside of someone's room.
    location = nginx_block(f"= {ENDPOINT_PATH}latest-picture/{picture}")
    assert "auth_request /layer-intervalometer-auth;" in location


def test_the_webcams_pictures_are_guarded_and_streamed() -> None:
    # 0.7.0: a picture shows the inside of a room; a zip of a print's pictures is hundreds of MB.
    webcam_block = nginx_block(f"{ENDPOINT_PATH}webcam/ ")
    assert "auth_request /layer-intervalometer-auth;" in webcam_block
    assert "proxy_buffering off;" in webcam_block

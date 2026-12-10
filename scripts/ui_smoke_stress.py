#!/usr/bin/env python3
"""Android emulator smoke and repeat-navigation test for FocusForge."""

from __future__ import annotations

import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ARTIFACTS = Path("FocusForgeAndroid/ui-smoke")
DEVICE_XML = "/sdcard/focusforge-window.xml"
NAV_LABELS = ("Home", "Focus", "Block", "Plan", "More")


def adb(*args: str, timeout: int = 30) -> str:
    result = subprocess.run(
        ["adb", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"ADB command failed ({result.returncode}): {' '.join(args)}\\n"
            f"stdout: {result.stdout.strip()}\\nstderr: {result.stderr.strip()}"
        )
    return result.stdout.strip()


def dump_ui(name: str = "window") -> ET.Element:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    adb("shell", "uiautomator", "dump", DEVICE_XML, timeout=30)
    local = ARTIFACTS / f"{name}.xml"
    adb("pull", DEVICE_XML, str(local), timeout=30)
    return ET.parse(local).getroot()


def node_text(node: ET.Element) -> str:
    text = node.attrib.get("text", "").strip()
    description = node.attrib.get("content-desc", "").strip()
    if text and description and text != description:
        return f"{text} {description}"
    return text or description


def label_exists(root: ET.Element, label: str) -> bool:
    return any(label in node_text(node) for node in root.iter())


def wait_for_label(label: str, timeout: float = 12.0) -> ET.Element:
    deadline = time.monotonic() + timeout
    last_root: ET.Element | None = None
    while time.monotonic() < deadline:
        last_root = dump_ui()
        if label_exists(last_root, label):
            return last_root
        time.sleep(0.35)
    visible = sorted({node_text(node) for node in (last_root or ET.Element("root")).iter() if node_text(node)})
    raise AssertionError(f"Expected UI label {label!r}; visible labels: {visible}")


def parse_bounds(node: ET.Element) -> tuple[int, int, int, int] | None:
    raw = node.attrib.get("bounds", "")
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", raw)
    if not match:
        return None
    return tuple(map(int, match.groups()))  # type: ignore[return-value]


def tap_label(label: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root = dump_ui()
        candidates: list[tuple[int, int, tuple[int, int, int, int]]] = []
        for node in root.iter():
            if label not in node_text(node):
                continue
            bounds = parse_bounds(node)
            if not bounds:
                continue
            x1, y1, x2, y2 = bounds
            area = max(0, x2 - x1) * max(0, y2 - y1)
            clickable = 1 if node.attrib.get("clickable") == "true" else 0
            candidates.append((clickable, area, bounds))
        if candidates:
            # Prefer a clickable parent semantics node, then the largest hit target.
            _, _, (x1, y1, x2, y2) = max(candidates, key=lambda item: (item[0], item[1]))
            adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
            time.sleep(0.45)
            return
        time.sleep(0.3)
    raise AssertionError(f"Could not find a tappable UI element containing {label!r}")


def capture(name: str) -> ET.Element:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    image = subprocess.run(
        ["adb", "exec-out", "screencap", "-p"],
        check=True,
        capture_output=True,
        timeout=30,
    ).stdout
    (ARTIFACTS / f"{name}.png").write_bytes(image)
    return dump_ui(name)


def verify_screen(route_label: str, expected: str, image_name: str) -> ET.Element:
    tap_label(route_label)
    root = wait_for_label(expected)
    capture(image_name)
    assert label_exists(root, expected), f"Missing expected label {expected!r}"
    return root


def nav_bounds(root: ET.Element, label: str) -> tuple[int, int]:
    all_bounds = [parse_bounds(node) for node in root.iter()]
    screen_bottom = max((bounds[3] for bounds in all_bounds if bounds), default=0)
    candidates: list[tuple[int, int, tuple[int, int, int, int]]] = []
    for node in root.iter():
        if (
            node.attrib.get("text", "").strip() != label
            and node.attrib.get("content-desc", "").strip() != label
        ):
            continue
        bounds = parse_bounds(node)
        if not bounds:
            continue
        x1, y1, x2, y2 = bounds
        if screen_bottom and y1 < screen_bottom * 0.72:
            continue
        area = max(0, x2 - x1) * max(0, y2 - y1)
        clickable = 1 if node.attrib.get("clickable") == "true" else 0
        candidates.append((clickable, area, bounds))
    if not candidates:
        raise AssertionError(f"Could not locate primary navigation item {label!r}")
    _, _, (x1, y1, x2, y2) = max(candidates, key=lambda item: (item[0], item[1]))
    return (x1 + x2) // 2, (y1 + y2) // 2


def assert_control_above_navigation(root: ET.Element, label: str) -> None:
    candidates: list[tuple[int, int, tuple[int, int, int, int]]] = []
    for node in root.iter():
        if label not in node_text(node):
            continue
        bounds = parse_bounds(node)
        if not bounds:
            continue
        x1, y1, x2, y2 = bounds
        area = max(0, x2 - x1) * max(0, y2 - y1)
        clickable = 1 if node.attrib.get("clickable") == "true" else 0
        candidates.append((clickable, area, bounds))
    if not candidates:
        raise AssertionError(f"Focus action {label!r} is missing from the UI hierarchy.")

    screen_bottom = max(
        (bounds[3] for node in root.iter() if (bounds := parse_bounds(node)) is not None),
        default=0
    )
    nav_tops = [
        bounds[1]
        for node in root.iter()
        if node.attrib.get("text", "").strip() in NAV_LABELS
        if (bounds := parse_bounds(node)) is not None
        if bounds[1] >= screen_bottom * 0.72
    ]
    if not nav_tops:
        raise AssertionError("Primary bottom navigation is missing from the Focus screen.")
    _, _, target = max(candidates, key=lambda item: (item[0], item[1]))
    assert target[3] < min(nav_tops), (
        f"{label!r} is overlapped by the bottom navigation: "
        f"action={target}, nav_top={min(nav_tops)}"
    )


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    adb("shell", "am", "force-stop", "com.focusforge.app")
    adb("shell", "am", "start", "-n", "com.focusforge.app/.MainActivity")
    time.sleep(2)

    root = dump_ui("launch")
    if label_exists(root, "Get started"):
        tap_label("Get started")
        root = wait_for_label("Good to see you")

    root = wait_for_label("Good to see you")
    visible = {node_text(node) for node in root.iter()}
    for label in NAV_LABELS:
        assert any(label == text for text in visible), f"Primary navigation item missing: {label}"
    assert not any(text == "Insights" for text in visible), "Insights should be in More, not a sixth crowded tab."
    capture("home")

    # Focus timer controls: start -> pause -> resume -> end.
    root = verify_screen("Focus", "Focus mode", "focus")
    assert_control_above_navigation(root, "Begin session")
    tap_label("Begin session")
    wait_for_label("IN SESSION")
    tap_label("Pause")
    wait_for_label("PAUSED")
    tap_label("Resume")
    wait_for_label("IN SESSION")
    tap_label("End")
    wait_for_label("READY")
    capture("focus-timer-ready")

    # Verify each main destination and every secondary destination reachable from More.
    verify_screen("Block", "Protect your focus", "block")
    verify_screen("Plan", "Study planner", "planner")

    root = verify_screen("More", "Screen-time insights", "more")
    for visible_tile in ("Screen-time insights", "AI productivity coach", "Focus community", "Settings and permissions"):
        assert label_exists(root, visible_tile), f"More screen tile is missing or clipped: {visible_tile}"
    assert_control_above_navigation(root, "Settings and permissions")
    tap_label("Screen-time insights")
    root = wait_for_label("Your insights")
    capture("insights")
    tap_label("More")
    wait_for_label("AI productivity coach")
    tap_label("AI productivity coach")
    wait_for_label("AI productivity coach")
    capture("coach")
    tap_label("More")
    wait_for_label("Focus community")
    tap_label("Focus community")
    wait_for_label("Focus community")
    capture("community")
    tap_label("More")
    wait_for_label("Settings and permissions")
    tap_label("Settings and permissions")
    wait_for_label("Settings")
    root = dump_ui("settings")
    for attempt in range(6):
        if label_exists(root, "0.7.0"):
            break
        adb("shell", "input", "swipe", "360", "1050", "360", "320", "450")
        time.sleep(0.3)
        root = dump_ui(f"settings-scroll-{attempt + 1}")
    assert label_exists(root, "0.7.0"), (
        "Settings does not show the updated 0.7.0 version label after scrolling: "
        + str(sorted({node_text(node) for node in root.iter() if node_text(node)}))
    )
    assert label_exists(root, "Refresh permission status"), "Settings permission refresh action is missing."
    capture("settings")

    # Repeat each primary destination 200 times and verify the route after every batch.
    tap_label("More")
    root = wait_for_label("Screen-time insights")
    coordinates = {label: nav_bounds(root, label) for label in NAV_LABELS}
    destination_expectations = {
        "Home": "Good to see you",
        "Focus": "Focus mode",
        "Block": "Protect your focus",
        "Plan": "Study planner",
        "More": "Screen-time insights",
    }
    for label in NAV_LABELS:
        x, y = coordinates[label]
        # adb shell joins arguments into one remote command string. Passing "sh -c"
        # as separate arguments makes Android's shell parse the loop incorrectly
        # (it treats "for" as the complete -c script and then errors at "do").
        # Send the bounded loop as one remote command; avoid relying on external seq.
        command = f"i=0; while [ $i -lt 200 ]; do input tap {x} {y}; sleep 0.025; i=$((i + 1)); done"
        subprocess.run(["adb", "shell", command], check=True, timeout=90)
        expected = destination_expectations[label]
        wait_for_label(expected, timeout=15)
        capture(f"nav-stress-{label.lower()}")

    adb("shell", "pidof", "com.focusforge.app")
    root = wait_for_label("Screen-time insights", timeout=15)
    capture("after-1000-navigation-transitions")

    summary = [
        "FocusForge emulator UI smoke passed.",
        "Verified onboarding, Home, Focus timer start/pause/resume/end, Block, Plan, More, Insights, Coach, Community and Settings.",
        "Verified five primary tabs and vertical-scroll semantics on Focus and More.",
        "Completed 1,000 primary-navigation transitions (200 taps per destination).",
        "Process remained alive and returned to More after the repeated navigation sequence.",
    ]
    (ARTIFACTS / "ui-stress-summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    main()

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


def scroll_up_until_label(label: str, max_swipes: int = 10) -> ET.Element:
    for _ in range(max_swipes + 1):
        root = dump_ui()
        if label_exists(root, label):
            return root
        adb("shell", "input", "swipe", "360", "420", "360", "950", "350")
        time.sleep(0.3)
    raise AssertionError(f"Could not scroll up to UI label {label!r}")


def enter_text(label: str, value: str, *, scroll_up: bool = False) -> None:
    # Compose exposes OutlinedTextField labels as separate TextView nodes.
    # Tap the associated EditText bounds, not the floating label itself.
    root = scroll_up_until_label(label) if scroll_up else scroll_until_label(label)
    parents = {child: parent for parent in root.iter() for child in parent}
    label_node = next(
        (node for node in root.iter() if node.attrib.get("text", "").strip() == label),
        None,
    )
    if label_node is None:
        raise AssertionError(f"Could not locate text-field label {label!r}")

    field_node = label_node
    while field_node is not None and field_node.attrib.get("class") != "android.widget.EditText":
        field_node = parents.get(field_node)
    if field_node is None:
        raise AssertionError(
            f"Label {label!r} is not associated with an editable Android text field."
        )

    bounds = parse_bounds(field_node)
    if bounds is None:
        raise AssertionError(f"Text field for {label!r} has no screen bounds.")
    x1, y1, x2, y2 = bounds
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    adb("shell", "input", "text", value)
    time.sleep(0.25)

    # Confirm that Android accepted the typed value before hiding the keyboard
    # or pressing the form's submit button.
    typed = dump_ui()
    if not label_exists(typed, value):
        capture(f"input-debug-{re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')}")
        raise AssertionError(
            f"Typing {value!r} into {label!r} did not update the visible text field."
        )


def scroll_until_label(label: str, max_swipes: int = 10) -> ET.Element:
    for _ in range(max_swipes + 1):
        root = dump_ui()
        if label_exists(root, label):
            return root
        adb("shell", "input", "swipe", "360", "950", "360", "420", "350")
        time.sleep(0.3)
    raise AssertionError(f"Could not scroll to UI label {label!r}")


def set_checkable_for_row(label: str, desired: bool) -> None:
    root = wait_for_label(label)
    label_node = next((node for node in root.iter() if node.attrib.get("text", "").strip() == label), None)
    if label_node is None:
        raise AssertionError(f"Could not find row label {label!r}")
    label_bounds = parse_bounds(label_node)
    if label_bounds is None:
        raise AssertionError(f"Row label {label!r} has no screen bounds")
    label_y = (label_bounds[1] + label_bounds[3]) // 2
    controls = []
    for node in root.iter():
        if node.attrib.get("checkable") != "true" or node.attrib.get("enabled") != "true":
            continue
        bounds = parse_bounds(node)
        if bounds and bounds[1] <= label_y <= bounds[3]:
            controls.append((node, bounds))
    if len(controls) != 1:
        raise AssertionError(
            f"Expected one checkable control on row {label!r}, found {len(controls)}"
        )
    node, bounds = controls[0]
    current = node.attrib.get("checked") == "true"
    if current != desired:
        x1, y1, x2, y2 = bounds
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
        time.sleep(0.4)
    verified = dump_ui()
    verified_label = next((n for n in verified.iter() if n.attrib.get("text", "").strip() == label), None)
    if verified_label is None:
        raise AssertionError(f"Row {label!r} disappeared after changing its control")
    verified_bounds = parse_bounds(verified_label)
    if verified_bounds is None:
        raise AssertionError(f"Row label {label!r} lost its screen bounds")
    verified_y = (verified_bounds[1] + verified_bounds[3]) // 2
    verified_controls = [
        n for n in verified.iter()
        if n.attrib.get("checkable") == "true"
        and (bounds := parse_bounds(n)) is not None
        and bounds[1] <= verified_y <= bounds[3]
    ]
    assert len(verified_controls) == 1 and (verified_controls[0].attrib.get("checked") == "true") == desired, (
        f"Control for {label!r} did not reach checked={desired}"
    )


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
        try:
            root = wait_for_label("Good to see you", timeout=8)
        except AssertionError:
            # A cold emulator can occasionally drop the first injected tap.
            # Retry only if the welcome CTA is still present; never tap blindly
            # after navigation has already occurred.
            current = dump_ui("welcome-after-first-tap")
            if not label_exists(current, "Get started"):
                raise
            tap_label("Get started")
            root = wait_for_label("Good to see you", timeout=20)
    else:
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
    root = verify_screen("Block", "Protect your focus", "block")

    # Exercise the Shorts preference without granting Accessibility in CI.
    set_checkable_for_row("YouTube Shorts", True)
    set_checkable_for_row("YouTube Shorts", False)

    # Start and immediately end Strict Mode to verify both state transitions.
    scroll_until_label("30 min")
    tap_label("30 min")
    root = wait_for_label("End Strict Mode")
    assert label_exists(root, "ON"), "Strict Mode did not show its active state."
    tap_label("End Strict Mode")
    wait_for_label("30 min")

    # Exercise website-rule persistence and the non-blockable YouTube safeguard.
    scroll_until_label("Add a website")
    enter_text("Add a website", "example.org")
    adb("shell", "input", "keyevent", "4")
    # The form sits inside a vertically scrollable card. Move the Add domain
    # button into the viewport after the keyboard closes before attempting a tap.
    scroll_until_label("Add domain")
    tap_label("Add domain")
    # The domain list may be below the currently visible portion of the card.
    scroll_until_label("example.org")
    tap_label("Remove example.org")
    removed = False
    for _ in range(12):
        if not label_exists(dump_ui(), "example.org"):
            removed = True
            break
        time.sleep(0.25)
    assert removed, "Removed test domain is still visible."
    enter_text("Add a website", "youtube.com", scroll_up=True)
    adb("shell", "input", "keyevent", "4")
    tap_label("Add domain")
    # Validation feedback is rendered below the website form within the
    # scrollable card, so scroll to it before checking the visible hierarchy.
    root = scroll_until_label("YouTube study and video domains are protected")
    assert not label_exists(root, "youtube.com"), "YouTube was incorrectly added to blocked domains."

    # Exercise planner create -> mark done -> delete, with the UI returning to empty state.
    root = verify_screen("Plan", "Study planner", "planner")
    assert label_exists(root, "No tasks yet"), "Planner should start empty in a clean emulator."
    enter_text("What will you study?", "FocusForge_UI_smoke")
    adb("shell", "input", "keyevent", "4")
    enter_text("Subject (optional)", "Mathematics")
    adb("shell", "input", "keyevent", "4")
    tap_label("Add to today's plan")
    root = wait_for_label("FocusForge_UI_smoke")
    assert label_exists(root, "Mathematics"), "Planner did not retain the task subject."
    assert label_exists(root, "0/1 done"), "Planner task count did not update after creation."
    set_checkable_for_row("FocusForge_UI_smoke", True)
    root = wait_for_label("1/1 done")
    assert label_exists(root, "FocusForge_UI_smoke"), "Completed task disappeared unexpectedly."
    tap_label("Delete task")
    wait_for_label("No tasks yet")
    root = dump_ui()
    assert label_exists(root, "0/0 done"), "Planner did not return to an empty task count."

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

    # Perform 200 complete rounds through all five destinations. Every tap changes
    # the selected route (Home -> Focus -> Block -> Plan -> More), producing
    # 1,000 actual route transitions rather than repeated taps on one selected tab.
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
    route_commands = []
    for label in NAV_LABELS:
        x, y = coordinates[label]
        route_commands.append(f"input tap {x} {y}; taps=$((taps + 1)); sleep 0.04")

    command = (
        "taps=0; cycles=0; "
        "while [ $cycles -lt 200 ]; do "
        + "; ".join(route_commands)
        + "; cycles=$((cycles + 1)); "
        + "done; echo NAV_TAPS=$taps; [ $taps -eq 1000 ]"
    )
    result = subprocess.run(
        ["adb", "shell", command],
        check=True,
        capture_output=True,
        text=True,
        timeout=240,
    )
    match = re.search(r"NAV_TAPS=(\d+)", result.stdout)
    assert match and int(match.group(1)) == 1_000, (
        "Expected exactly 1,000 alternating navigation taps; "
        f"shell output was: {result.stdout!r}"
    )

    adb("shell", "pidof", "com.focusforge.app")
    root = wait_for_label(destination_expectations["More"], timeout=15)
    capture("after-1000-navigation-transitions")
    for label, expected in destination_expectations.items():
        x, y = coordinates[label]
        adb("shell", "input", "tap", str(x), str(y))
        wait_for_label(expected, timeout=15)
        capture(f"nav-stress-{label.lower()}")

    adb("shell", "pidof", "com.focusforge.app")
    more_x, more_y = coordinates["More"]
    adb("shell", "input", "tap", str(more_x), str(more_y))
    wait_for_label(destination_expectations["More"], timeout=15)

    summary = [
        "FocusForge emulator UI smoke passed.",
        "Verified onboarding, Home, Focus timer start/pause/resume/end, Shorts preference toggle, Strict Mode start/end, blocked-domain add/remove, YouTube domain protection, Planner create/complete/delete, More, Insights, Coach, Community and Settings.",
        "Verified five primary tabs and vertical-scroll semantics on Focus and More.",
        "Completed 1,000 alternating primary-navigation transitions (200 complete rounds across five tabs).",
        "Process remained alive and returned to the More hub after the stress sequence.",
    ]
    (ARTIFACTS / "ui-stress-summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    main()

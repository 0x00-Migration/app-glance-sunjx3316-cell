"""Exercise the installed Glance app twice through the Dopame desktop."""

import time


NAVIGATION = (270, 105, 533, 153)
EDITOR_TOP = (264, 106, 1010, 292)
DASHBOARD = (264, 155, 1014, 661)
RSS_FORM = (291, 300, 640, 665)
BOOKMARK_FORM = (655, 303, 1000, 664)
SAVE_REGION = (870, 203, 1007, 287)
# The guest OCR can read the small, bold "RSS" in the settings row as "aS".
SAMPLE_TITLE = r"内\s*置\s*(?:RSS|aS)\s*示\s*例"
SAMPLE_ITEM = r"本\s*[机機]\s*RSS\s*验\s*[收枚]\s*示\s*例"
HOME_MARK = r"Glance\s*官\s*方\s*项\s*目"
GROUP = "Travel Notes"
FIRST = "Map Atlas"
SECOND = "City Guide"


def visible(screen, pattern, rect, timeout=27):
    return screen.wait_for(pattern, rect, timeout, invert=True)


def nav(screen, pattern, coordinate):
    found = screen.find(pattern, NAVIGATION, invert=True)
    screen.press(*(found or coordinate))


def home(screen, titles=()):
    nav(screen, r"首\s*页", (351, 124))
    visible(screen, HOME_MARK, DASHBOARD, 55)
    for title in titles:
        visible(screen, title, DASHBOARD)


def feed(screen):
    nav(screen, r"订\s*阅", (406, 124))
    visible(screen, SAMPLE_ITEM, DASHBOARD, 45)


def open_editor(screen):
    nav(screen, r"编\s*辑\s*面\s*板", (475, 124))
    visible(screen, r"面\s*板\s*设\s*置", EDITOR_TOP, 55)
    visible(screen, r"设\s*置\s*已\s*载\s*入", EDITOR_TOP, 40)


def editor_top(screen):
    return_link = r"返\s*回\s*面\s*板"
    if screen.find(return_link, EDITOR_TOP, invert=True):
        return
    # Focus the page's right padding so Home scrolls the document, even after a form edit.
    screen.press(1023, 110)
    screen.key("ctrl-home")
    if screen.find(return_link, EDITOR_TOP, invert=True):
        return
    # The guest may apply a different wheel direction from the old image.
    for steps in (-18, 36):
        screen.scroll(927, 577, steps)
        if screen.find(return_link, EDITOR_TOP, invert=True):
            return
    visible(screen, return_link, EDITOR_TOP)


def find_by_scrolling(screen, pattern, rect, *, field=False):
    for _ in range(9):
        point = screen.find(pattern, rect, invert=True)
        if point is not None and (not field or point[1] <= 630):
            return point
        screen.scroll(928, 577, 3)
        time.sleep(0.2)
    screen.snapshot("glance-control-missing")
    raise AssertionError(f"The Glance editor did not show {pattern!r}")


def bookmark(screen, title, path):
    for label, value in (
        (r"分\s*组\s*名\s*称", GROUP),
        (r"书\s*签\s*名\s*称", title),
    ):
        _, y = find_by_scrolling(screen, label, BOOKMARK_FORM, field=True)
        screen.press(808, y + 31)
        screen.fill(value)
    _, y = find_by_scrolling(screen, r"书\s*签\s*网\s*址", BOOKMARK_FORM, field=True)
    screen.press(808, y + 31)
    # The November guest types a bare VNC colon as an unshifted semicolon.
    screen.fill("https")
    screen.key("shift-;")
    screen.type(f"//example.org/{path}")
    screen.snapshot(f"glance-bookmark-form-{path}")
    # The only button directly under the URL field has its own dark fill.
    action = (668, y + 76, 786, min(688, y + 126))
    button = screen.filled_button(action, (27, 26, 33), min_width=72)
    screen.press(*(button or visible(screen, r"添\s*加\s*书\s*签\s*分\s*组", action)))


def add_sample(screen):
    click = find_by_scrolling(screen, r"使\s*用\s*内\s*置\s*示\s*例", RSS_FORM)
    screen.press(*click)
    editor_top(screen)
    # The title in the subscription list is distinct from the example button.
    visible(screen, SAMPLE_TITLE, RSS_FORM)


def save(screen, round_number):
    editor_top(screen)
    button = screen.filled_button(SAVE_REGION, (235, 212, 158), min_width=42)
    if button is None:
        button = visible(screen, r"保\s*存\s*面\s*板", EDITOR_TOP)
    screen.press(*button)
    visible(screen, r"已\s*保\s*存", EDITOR_TOP, 25)
    screen.snapshot(f"glance-round-{round_number}-saved-editor")
    capture_saved_state(screen, round_number, "after-save")
    screen.press(*visible(screen, r"返\s*回\s*面\s*板", EDITOR_TOP))
    visible(screen, HOME_MARK, DASHBOARD, 45)


def capture_saved_state(screen, round_number, stage):
    # Resolve the runtime's data mount for the isolated Glance test app, then record a checksum.
    evidence = screen.guest_command(r"""
        for pid in $(pgrep -u tester -x bun); do
            grep -q 'acdes-run-app::glance:' "/proc/$pid/cgroup" || continue
            data=$(tr '\000' '\n' <"/proc/$pid/environ" | sed -n 's/^ACDE_APP_DATA=//p' | head -n1)
            case "$data" in
                /*)
                    printf 'Glance backend %s uses %s\n' "$pid" "$data"
                    file="/proc/$pid/root$data/settings.json"
                    sha256sum "$file" 2>&1 || true
                    grep -F " $data " "/proc/$pid/mountinfo" || true
                    ;;
            esac
        done
        find /home/tester/.local/share/acde /home/tester/.local/state -maxdepth 6 -type f \
            -path '*glance*/settings.json' -exec sha256sum '{}' ';' 2>/dev/null || true
    """)
    (screen.evidence / f"glance-round-{round_number}-{stage}-state.txt").write_text(evidence, encoding="utf-8")


def readback(screen, round_number, titles):
    capture_saved_state(screen, round_number, "before-close")
    screen.close_app("Glance")
    if screen.app_windows("Glance"):
        raise AssertionError("The original Glance window remained open")
    screen.snapshot(f"glance-round-{round_number}-fully-closed")
    screen.open_app("Glance")
    visible(screen, rf"(?:{HOME_MARK})|(?:{SAMPLE_ITEM})", DASHBOARD, 95)
    capture_saved_state(screen, round_number, "after-reopen")
    screen.snapshot(f"glance-round-{round_number}-initial-reopen")
    check_saved(screen, titles, f"glance-round-{round_number}")


def check_saved(screen, titles, evidence):
    if not screen.find(HOME_MARK, DASHBOARD, invert=True):
        nav(screen, r"首\s*页", (351, 124))
        visible(screen, HOME_MARK, DASHBOARD, 55)
    for title in (GROUP, *titles):
        visible(screen, title, DASHBOARD, 55)
    screen.snapshot(evidence + "-bookmarks-after-reopen")
    feed(screen)
    screen.snapshot(evidence + "-rss-after-reopen")
    home(screen, titles)
    open_editor(screen)
    visible(screen, SAMPLE_TITLE, RSS_FORM)
    screen.snapshot(evidence + "-settings-after-reopen")


def verify_after_guest_reboot(screen, rounds):
    for attempt in range(2):
        screen.key("Escape")
        screen.open_app("Glance")
        try:
            visible(screen, rf"(?:{HOME_MARK})|(?:{SAMPLE_ITEM})", DASHBOARD, 95)
        except AssertionError:
            # The desktop can draw before its launcher accepts input.
            if attempt or screen.app_windows("Glance"):
                raise
        else:
            break
    capture_saved_state(screen, rounds, "after-guest-reboot")
    check_saved(screen, (FIRST, SECOND)[:rounds], "glance-after-guest-reboot")
    print("PASS Glance guest reboot: original RSS and bookmarks are still visible", flush=True)


def run(screen, rounds=2):
    visible(screen, HOME_MARK, DASHBOARD, 85)
    screen.snapshot("glance-initial-home")
    open_editor(screen)
    if screen.find(SAMPLE_TITLE, RSS_FORM, invert=True):
        raise AssertionError("A fresh Glance profile already contained the test subscription")
    add_sample(screen)
    bookmark(screen, FIRST, "atlas")
    save(screen, 1)
    home(screen, (FIRST,))
    feed(screen)
    readback(screen, 1, (FIRST,))
    print(f"PASS Glance guest round 1/{rounds}: saved the built-in RSS and bookmark, and recovered both after fully closing", flush=True)

    if rounds == 1:
        return

    screen.press(*visible(screen, r"删\s*除", RSS_FORM))
    visible(screen, r"还\s*没\s*有\s*RSS\s*订\s*阅", RSS_FORM)
    add_sample(screen)
    bookmark(screen, SECOND, "city")
    save(screen, 2)
    home(screen, (FIRST, SECOND))
    feed(screen)
    readback(screen, 2, (FIRST, SECOND))
    print("PASS Glance guest round 2/2: replaced the RSS, added a second bookmark in the original group, and recovered all data after fully closing", flush=True)

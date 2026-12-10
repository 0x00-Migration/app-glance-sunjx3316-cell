"""Exercise the installed Puter app through the tester's visible desktop."""

import base64
import re
import shlex
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory


APP = (240, 90, 1040, 690)
SIDEBAR = (248, 100, 500, 640)
USER_MENU = (245, 410, 600, 690)
AUTH = (405, 130, 885, 685)
ACCOUNT_NAME = (245, 600, 510, 690)
TOOLBAR = (480, 90, 1040, 144)
FILE_ROWS = (480, 138, 1040, 650)
VISIBLE_DASHBOARD_ROWS = (476, 165, 591, 244)
EXPLORER_TITLE = (705, 206, 972, 244)
EXPLORER_FILES = (598, 251, 1024, 555)
FILES = r"^(?:Files|文\s*件)$"
SIGNUP = r"Create (?:Free )?Account|Sign Up|创\s*建\s*(?:免\s*费\s*)?账\s*户|注\s*册"
LOCAL = r"Use a local account|使\s*用\s*本\s*机\s*账\s*[户号]"
LOGIN_FIELD = r"Email or Username|(?:电\s*子\s*)?邮\s*箱\s*或\s*用\s*户\s*名"
LOGIN = r"^(?:Log In|Sign In|登\s*录)$"
PASSWORD = r"^(?:Password|密\s*码)$"
CONFIRM_PASSWORD = r"Confirm (?:your )?Password|确\s*认\s*密\s*码|再\s*次\s*输\s*入\s*密\s*码"
LOG_OUT = r"^(?:Log Out|Sign Out|退\s*出\s*(?:登\s*录)?)$"
TEMPORARY_LOGOUT = r"Save account before logging out|退\s*出\s*前\s*保\s*存\s*账\s*户"
CLOSE_AND_LOG_OUT = r"Close Windows and Log Out|关\s*闭\s*窗\s*口\s*并\s*退\s*出"
TRASH = r"\bTrash\b|回\s*收\s*站"
SAVED = r"已\s*保\s*存"
NEW_WINDOW = r"New Window|新\s*窗\s*口"
FIXTURE_DIR = "/home/tester/Downloads"
TEST_PASSWORD = "Ace7.paper"


def token(text):
    return rf"(?<![\w-]){re.escape(text)}(?![\w-])"


def field(screen, label, value):
    # Puter's authentication labels are associated with their inputs.
    screen.click_text(label, AUTH)
    screen.fill(value)


def read_revealed_password(screen):
    from PIL import Image

    # In the original form the next tab stop is the password eye button.
    # Keep its temporary image outside the published evidence directory.
    screen.key("Tab")
    screen.key("space")
    try:
        with TemporaryDirectory(prefix="puter-guest-password-") as temporary:
            frame = Path(temporary) / "frame.png"
            crop = Path(temporary) / "auth.png"
            time.sleep(0.25)
            screen._capture(frame)
            with Image.open(frame) as image:
                region = image.crop(AUTH)
                region.resize((region.width * 3, region.height * 3)).save(crop)
            return subprocess.check_output(
                ["tesseract", str(crop), "stdout", "--psm", "11", "-l", "eng"],
                stderr=subprocess.DEVNULL, text=True, timeout=20,
            )
    finally:
        screen.key("space")


def password_field(screen, label, value, *, verify_input=True):
    screen.click_text(label, AUTH)
    screen.key("ctrl-a")
    screen.type_password(value)
    if verify_input and not re.search(token(value), read_revealed_password(screen)):
        # Send the RFB keysyms directly as a fallback when the old guest
        # translates a shifted event differently from a literal character.
        screen.click_text(label, AUTH)
        screen.key("ctrl-a")
        screen.type(value)
        visible = read_revealed_password(screen)
        if not re.search(token(value), visible):
            shape = "lowercase only" if re.search(token(value.lower()), visible) else "different characters"
            raise AssertionError(f"Guest password keyboard verification failed ({shape})")
    x, y = screen.wait_for(label, AUTH)
    screen.click(x, y)
    return y


def submit_auth(screen, label, password_y, tabs, username):
    # The form header repeats the submit caption. Search only below the
    # final password label before using the form's ordinary keyboard order.
    button = screen.find(label, (AUTH[0], password_y + 10, AUTH[2], AUTH[3]))
    if button:
        screen.click(*button)
    else:
        for _ in range(tabs):
            screen.key("Tab")
        screen.key("Return")
    screen.wait_for(token(username), ACCOUNT_NAME, timeout=70)
    screen.wait_for(FILES, SIDEBAR)


def open_user_menu(screen, username=None):
    expand_sidebar(screen)
    if username:
        screen.click_text(token(username), ACCOUNT_NAME)
    else:
        # Fresh Puter opens its Apps dashboard with a temporary account.
        screen.click(322, 650)
    screen.wait_for(LOG_OUT, USER_MENU)


def log_out(screen, username=None):
    open_user_menu(screen, username)
    screen.click_text(LOG_OUT, USER_MENU)
    screen.wait_for(rf"(?:{LOGIN_FIELD})|(?:{TEMPORARY_LOGOUT})|(?:{CLOSE_AND_LOG_OUT})", AUTH, timeout=50)
    if screen.find(TEMPORARY_LOGOUT, (470, 275, 810, 375)):
        if username is not None:
            raise AssertionError("The named test account unexpectedly appeared as a temporary account")
        # The solid-red button's white text is missed by OCR on this screen.
        # Click it only after identifying the pristine temporary-account alert.
        screen.snapshot("puter-fresh-guest-logout-confirmation")
        screen.click(640, 454)
    elif close_all := screen.find(CLOSE_AND_LOG_OUT, AUTH):
        screen.click(*close_all)
    screen.wait_for(LOGIN_FIELD, AUTH, timeout=50)


def register(screen, username, password, label):
    if not screen.find(LOGIN_FIELD, AUTH) and not screen.find(LOCAL, AUTH):
        log_out(screen)
    if not screen.find(LOCAL, AUTH):
        screen.click_text(SIGNUP, AUTH)
    if not screen.find(LOCAL, AUTH):
        email_form = screen.find(r"Sign up with email|使\s*用\s*邮\s*箱\s*注\s*册", AUTH)
        if email_form:
            screen.click(*email_form)
    screen.click_text(LOCAL, AUTH)
    field(screen, r"^(?:Username|用\s*户\s*名)$", username)
    screen.wait_for(r"puter\s*\.\s*test", (470, 384, 810, 424))
    screen.snapshot(f"puter-{label}-offline-account")
    password_field(screen, PASSWORD, password)
    confirm_y = password_field(screen, CONFIRM_PASSWORD, password)
    submit_auth(screen, SIGNUP, confirm_y, 2, username)
    screen.snapshot(f"puter-{label}-registered")


def log_in(screen, username, password, label):
    field(screen, LOGIN_FIELD, username)
    # The submitted login and expected visible account verify the password.
    password_y = password_field(screen, PASSWORD, password, verify_input=False)
    submit_auth(screen, LOGIN, password_y, 3, username)
    screen.snapshot(f"puter-{label}-signed-in")


def expand_sidebar(screen):
    if not screen.find(FILES, SIDEBAR):
        screen.click(265, 124)
        screen.wait_for(FILES, SIDEBAR)


def files(screen, username):
    expand_sidebar(screen)
    screen.click_text(FILES, SIDEBAR)
    # Leave room for the breadcrumb and the list column headers at 800px.
    screen.click(463, 120)
    screen.wait_for(token(username), TOOLBAR)
    screen.wait_for(NEW_WINDOW, TOOLBAR)


def open_folder(screen, name, *, keyboard=False):
    item = screen.wait_for(token(name), FILE_ROWS)
    if keyboard:
        # Cold-boot grid views can register two slow VNC clicks as selection.
        # Enter opens the selected item through the real Files shortcut.
        screen.press(*item)
        screen.key("Return")
    else:
        screen.double_click(*item)
    screen.wait_for(token(name), TOOLBAR)


def click_file_tool(screen, tool):
    # The icon buttons are 32px wide with 10px gaps. The rightmost text
    # button ends 12px from the window edge, and its label is centered.
    label_x, toolbar_y = screen.wait_for(NEW_WINDOW, TOOLBAR)
    upload_x = 2 * label_x - APP[2] - 14
    screen.click(upload_x - {"upload": 0, "folder": 42, "view": 84}[tool], toolbar_y)


def new_folder(screen, name):
    click_file_tool(screen, "folder")
    # The original Files view creates the folder and selects its name for
    # editing. Its selection highlight made OCR misread the default label.
    time.sleep(1)
    screen.fill(name)
    screen.click(950, 590)
    open_folder(screen, name)


def seed_inputs(screen, payloads):
    # Seed ordinary files before using the real chooser. App storage changes
    # exclusively through Puter's visible controls.
    steps = [f"mkdir -p {shlex.quote(FIXTURE_DIR)}"]
    for name, data in payloads.items():
        encoded = base64.b64encode(data).decode("ascii")
        target = shlex.quote(f"{FIXTURE_DIR}/{name}")
        steps.append(f"printf %s {shlex.quote(encoded)} | base64 -d > {target}")
    screen.guest_command("runuser -u tester -- sh -c " + shlex.quote("set -e\n" + "\n".join(steps)))


def upload(screen, name, fixtures):
    click_file_tool(screen, "upload")
    screen.choose_download(name, fixtures)
    screen.wait_for(token(name), FILE_ROWS, timeout=45)


def open_editor(screen, name):
    screen.double_click(*screen.wait_for(token(name), FILE_ROWS))
    screen.wait_for(token(name), (267, 123, 814, 168), timeout=40)
    screen.wait_for(r"ORIGINAL\s+UTF8", (265, 235, 725, 325), timeout=15)


def back_to_files(screen, name):
    # The original editor's Return to Files control is next to Save.
    screen.press(894, 131)
    screen.wait_for(NEW_WINDOW, TOOLBAR)
    screen.wait_for(token(name), FILE_ROWS)


def edit(screen, name, marker, label):
    open_editor(screen, name)
    type_at_text_end(screen, marker, APP)
    screen.press(976, 131)
    screen.wait_for(SAVED, (264, 176, 510, 219), timeout=22)
    screen.wait_for(re.escape(marker), APP)
    screen.snapshot(f"puter-{label}-saved-editor")
    back_to_files(screen, name)
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP)
    back_to_files(screen, name)


def open_explorer(screen, directory, original, kept, label):
    screen.click_text(NEW_WINDOW, TOOLBAR)
    screen.wait_for(token(directory), EXPLORER_TITLE)
    # The floating Explorer leaves the name column visible to its left.
    # Keep both in place and read the two disjoint areas without switching.
    for name in (original, kept):
        screen.wait_for(token(Path(name).stem), VISIBLE_DASHBOARD_ROWS)
        screen.wait_for(token(name), EXPLORER_FILES)
    screen.snapshot(f"puter-{label}-two-files-views")


def type_at_text_end(screen, text, editor):
    # Clicking rendered file content, rather than the title or status, gives
    # the actual text area focus in either native window.
    text_point = screen.wait_for(r"ORIGINAL\s+UTF8", editor)
    screen.click(*text_point)
    screen.key("ctrl-end")
    screen.key("Return")
    screen.type(text)
    # Keep the caret away from the new text while reading the editor.
    screen.press(editor[2] - 100, editor[1] + 68)
    screen.wait_for(re.escape(text), editor)


def rename_and_trash(screen, original, renamed, kept, label):
    old_stem = token(Path(original).stem)
    new_stem = token(Path(renamed).stem)
    kept_stem = token(Path(kept).stem)
    screen.right_click(*screen.wait_for(old_stem, VISIBLE_DASHBOARD_ROWS))
    screen.click_text(r"^(?:Rename|重\s*命\s*名)$", APP)
    screen.fill(renamed)
    screen.key("Return")
    # This release commits on blur. A click in the first Files view's empty
    # space also works when the guest leaves focus in the input after Enter.
    screen.press(538, 402)
    row = screen.wait_for(new_stem, VISIBLE_DASHBOARD_ROWS)
    screen.wait_for(token(renamed), EXPLORER_FILES)
    wait_absent(screen, token(original), EXPLORER_FILES)
    screen.snapshot(f"puter-{label}-rename-both-views")
    screen.right_click(*row)
    screen.click_text(r"^(?:Delete|Move to Trash|删\s*除|移\s*到\s*回\s*收\s*站)$", APP)
    wait_absent(screen, new_stem, VISIBLE_DASHBOARD_ROWS)
    screen.wait_for(kept_stem, VISIBLE_DASHBOARD_ROWS)
    wait_absent(screen, token(renamed), EXPLORER_FILES)
    screen.wait_for(token(kept), EXPLORER_FILES)
    screen.snapshot(f"puter-{label}-trash-both-views")


def wait_absent(screen, pattern, rect, timeout=25):
    deadline = time.monotonic() + timeout
    missing = 0
    while time.monotonic() < deadline:
        missing = missing + 1 if screen.find(pattern, rect) is None else 0
        if missing == 2:
            return
        time.sleep(1)
    raise AssertionError(f"{pattern!r} still appeared after {timeout}s")


def check_view(screen, name):
    list_headers = r"^(?:Name|名\s*称)$"
    headers = (495, 137, 594, 168)
    screen.wait_for(NEW_WINDOW, TOOLBAR)
    if name == "list":
        screen.wait_for(list_headers, headers)
    else:
        wait_absent(screen, list_headers, headers)


def set_view(screen, name):
    if name == "list" and screen.find(r"^(?:Name|名\s*称)$", (495, 137, 594, 168)):
        return
    click_file_tool(screen, "view")
    options = {
        "grid": r"^(?:[✓√]\s*)?(?:Grid|网\s*格)$",
        "list": r"^(?:[✓√]\s*)?(?:List|列\s*表)$",
    }
    screen.click_text(options[name], (665, 120, 878, 211))
    check_view(screen, name)


def reopen(screen, username, password, label):
    caption = (575, 57, 705, 88)
    screen.wait_for(r"^Puter$", caption)
    screen.close_app("Puter")
    wait_absent(screen, r"^Puter$", caption)
    screen.snapshot(f"puter-{label}-closed")
    screen.open_app("Puter")
    if not check_active_account(screen, username):
        log_in(screen, username, password, label)
    files(screen, username)
    screen.snapshot(f"puter-{label}-reopened")


def check_active_account(screen, username):
    screen.wait_for(rf"(?:{FILES})|(?:{LOGIN_FIELD})|(?:{NEW_WINDOW})|Search apps|Add an app", APP, timeout=180)
    login = screen.find(LOGIN_FIELD, AUTH)
    if not login:
        expand_sidebar(screen)
    if login or not screen.find(token(username), ACCOUNT_NAME):
        if not login:
            log_out(screen)
        return False
    return True


def check_trash(screen, names, label):
    trash = screen.find(TRASH, (303, 627, 407, 672))
    screen.press(*(trash or (324, 651)))
    screen.wait_for(TRASH, (588, 91, 842, 135))
    for name in names:
        screen.wait_for(token(name), FILE_ROWS)
    screen.snapshot(f"puter-{label}-trash")


def check_saved(screen, name, marker):
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP, timeout=30)
    back_to_files(screen, name)


def verify_first_round_readback(screen):
    if not (screen.evidence / "puter-round-1-retained-saved-editor.png").exists():
        return
    reopen(screen, "reviewerleaf", TEST_PASSWORD, "readback-after-earlier-check")
    open_folder(screen, "EVIDENCE-A")
    check_saved(screen, "KEPT-A.txt", "PERSISTED ALPHA")
    screen.snapshot("puter-first-round-file-survived-app-restart")
    print("PASS Puter independent restart: original account, directory and modified first-round file", flush=True)


def verify_after_guest_reboot(screen, rounds):
    username = "reviewerleaf"
    screen.open_app("Puter")
    retained_login = check_active_account(screen, username)
    if not retained_login:
        log_in(screen, username, TEST_PASSWORD, "after-guest-reboot")
    files(screen, username)
    check_view(screen, "grid" if rounds == 1 else "list")
    open_folder(screen, "EVIDENCE-A", keyboard=True)
    check_saved(screen, "KEPT-A.txt", "PERSISTED ALPHA")
    if rounds == 2:
        open_folder(screen, "EVIDENCE-B", keyboard=True)
        check_saved(screen, "KEPT-B.txt", "PERSISTED BRAVO")
    check_trash(screen, ("TRASH-A.txt", "TRASH-B.txt")[:rounds], "after-guest-reboot")
    print(f"PASS Puter guest reboot: settings and files persisted, signed-in session retained: {retained_login}", flush=True)


def run(screen, rounds=2, on_signed_in=None):
    username = "reviewerleaf"
    alternate = "reviewerstory"
    password = TEST_PASSWORD
    first = ("EVIDENCE-A", "SOURCE-A.txt", "KEPT-A.txt", "TRASH-A.txt", "PERSISTED ALPHA")
    second = ("EVIDENCE-B", "SOURCE-B.txt", "KEPT-B.txt", "TRASH-B.txt", "PERSISTED BRAVO")
    source = "\ufeffORIGINAL UTF8\r\n本机验收\r\n".encode("utf-8")
    scenarios = (first, second)[:rounds]
    fixtures = {name: source for row in scenarios for name in row[1:3]}
    seed_inputs(screen, fixtures)

    try:
        screen.snapshot("puter-guest-original-start")
        register(screen, username, password, "round-1")
        log_out(screen, username)
        log_in(screen, username, password, "round-1")
        files(screen, username)
        if on_signed_in is not None:
            on_signed_in()

        for number, (folder, original, kept, trashed, marker) in enumerate(scenarios, 1):
            label = f"round-{number}"
            if number == 2:
                log_out(screen, username)
                register(screen, alternate, password, label)
                log_out(screen, alternate)
                log_in(screen, username, password, label)
                files(screen, username)
                open_folder(screen, first[0])

            new_folder(screen, folder)
            set_view(screen, "list")
            upload(screen, original, fixtures)
            edit(screen, original, f"EDITED ROUND {number}", label)
            upload(screen, kept, fixtures)
            edit(screen, kept, marker, label + "-retained")
            open_explorer(screen, folder, original, kept, label)
            rename_and_trash(screen, original, trashed, kept, label)
            mode = "grid" if number == 1 else "list"
            set_view(screen, mode)
            screen.snapshot(f"puter-{label}-{mode}")

            reopen(screen, username, password, label)
            check_view(screen, mode)
            open_folder(screen, first[0])
            check_saved(screen, first[2], first[4])
            if number == 2:
                open_folder(screen, second[0])
                check_saved(screen, second[2], second[4])
            check_trash(screen, [row[3] for row in (first, second)[:number]], label)
            print(f"PASS Puter guest round {number}: account, folder, upload, editor save, live rename and Trash, and genuine close/reopen", flush=True)
    except Exception:
        screen.snapshot("puter-acceptance-failed")
        raise

    screen.snapshot("puter-two-rounds-evidence" if rounds == 2 else "puter-one-round-evidence")

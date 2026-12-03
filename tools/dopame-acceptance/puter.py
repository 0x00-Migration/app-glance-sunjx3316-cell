"""Exercise the installed Puter app through the tester's visible desktop."""

import base64
import hashlib
import re
import secrets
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
VISIBLE_DASHBOARD_ROWS = (480, 139, 1040, 289)
EXPLORER_TITLE = (550, 159, 1040, 350)
LEFT_EDITOR = (247, 127, 641, 580)
RIGHT_EDITOR = (642, 127, 1040, 580)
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
TRASH = r"^(?:Trash|回\s*收\s*站)$"
BACK_TO_FILES = r"返\s*回\s*文\s*件"
SAVED = r"已\s*保\s*存"
CONFLICT = r"文\s*件\s*已\s*在\s*其\s*他\s*窗\s*口\s*修\s*改"
DISCARD_AND_CLOSE = r"放\s*弃\s*更\s*改\s*并\s*关\s*闭"
NEW_WINDOW = r"New Window|新\s*窗\s*口"
FIXTURE_DIR = "/home/tester/puter-acceptance-inputs"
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


def password_field(screen, label, value):
    screen.click_text(label, AUTH)
    screen.key("ctrl-a")
    screen.type_password(value)
    visible = read_revealed_password(screen)
    if not re.search(token(value), visible):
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
    screen.wait_for(rf"{re.escape(username)}\s*@\s*puter\s*\.\s*test", AUTH)
    screen.snapshot(f"puter-{label}-offline-account")
    password_field(screen, PASSWORD, password)
    confirm_y = password_field(screen, CONFIRM_PASSWORD, password)
    submit_auth(screen, SIGNUP, confirm_y, 2, username)
    screen.snapshot(f"puter-{label}-registered")


def log_in(screen, username, password, label):
    field(screen, LOGIN_FIELD, username)
    password_y = password_field(screen, PASSWORD, password)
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


def open_folder(screen, name):
    screen.double_click(*screen.wait_for(token(name), FILE_ROWS))
    screen.wait_for(token(name), TOOLBAR)


def click_file_tool(screen, tool):
    # The icon buttons are 32px wide with 10px gaps. The rightmost text
    # button ends 12px from the window edge, and its label is centered.
    label_x, toolbar_y = screen.wait_for(NEW_WINDOW, TOOLBAR)
    upload_x = 2 * label_x - APP[2] - 14
    screen.click(upload_x - {"upload": 0, "folder": 42, "view": 84}[tool], toolbar_y)


def new_folder(screen, name):
    click_file_tool(screen, "folder")
    screen.wait_for(r"New folder|新\s*建\s*文\s*件\s*夹|新\s*文\s*件\s*夹", FILE_ROWS)
    screen.fill(name)
    screen.key("Return")
    open_folder(screen, name)


def seed_inputs(screen, payloads):
    # Seed ordinary files before using the real chooser. App storage changes
    # exclusively through Puter's visible controls.
    steps = [f"install -d -m 700 {shlex.quote(FIXTURE_DIR)}"]
    for name, data in payloads.items():
        encoded = base64.b64encode(data).decode("ascii")
        target = shlex.quote(f"{FIXTURE_DIR}/{name}")
        steps.append(f"printf %s {shlex.quote(encoded)} | base64 -d > {target}")
    screen.guest_command("runuser -u tester -- sh -c " + shlex.quote("set -e\n" + "\n".join(steps)))


def upload(screen, name):
    click_file_tool(screen, "upload")
    screen.wait_for(r"Open File|Select File|Choose File|File name|打\s*开\s*文\s*件|选\s*择\s*文\s*件|文\s*件\s*名", timeout=25)
    screen.key("ctrl-l")
    screen.type(f"{FIXTURE_DIR}/{name}")
    screen.key("Return")
    screen.wait_for(token(name), FILE_ROWS, timeout=45)


def check_download(screen, name, data):
    screen.right_click(*screen.wait_for(token(name), FILE_ROWS))
    screen.click_text(r"^(?:Download|下\s*载)$", APP)
    expected = hashlib.sha256(data).hexdigest()
    path = shlex.quote(f"/home/tester/Downloads/{name}")
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        output = screen.guest_command(f"if test -f {path}; then sha256sum -- {path}; fi")
        if expected in output:
            return
        if output.strip():
            raise AssertionError(f"The downloaded file {name} did not match its source bytes")
        save = screen.find(r"^Save As$|另\s*存\s*为")
        if save:
            screen.key("Return")
        time.sleep(1)
    screen.snapshot(f"puter-download-{name.removesuffix('.txt')}-missing")
    raise AssertionError(f"The original Download action did not save {name} to Downloads")


def open_editor(screen, name, rows=FILE_ROWS, editor=APP):
    screen.double_click(*screen.wait_for(token(name), rows))
    screen.wait_for(BACK_TO_FILES, editor, timeout=40)
    screen.wait_for(token(name), editor)


def back_to_files(screen, name):
    screen.click_text(BACK_TO_FILES, APP)
    screen.wait_for(token(name), FILE_ROWS)


def edit(screen, name, marker, label):
    open_editor(screen, name)
    type_at_text_end(screen, marker, APP)
    screen.key("ctrl-s")
    screen.wait_for(SAVED, (250, 145, 1010, 320), timeout=30)
    screen.wait_for(re.escape(marker), APP)
    screen.snapshot(f"puter-{label}-saved-editor")
    back_to_files(screen, name)
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP)
    back_to_files(screen, name)


def open_explorer(screen, directory, original, kept, label):
    screen.click_text(NEW_WINDOW, TOOLBAR)
    title = screen.wait_for(token(directory), EXPLORER_TITLE)
    # Keep the explorer visible while making the dashboard's first two file
    # rows usable above it. Do not close or reopen the observing window.
    screen.drag(title, (title[0], 320))
    title = screen.wait_for(token(directory), (550, 246, 1040, 365))
    explorer_rows = (575, title[1] + 63, 1040, 660)
    for rect in (VISIBLE_DASHBOARD_ROWS, explorer_rows):
        for name in (original, kept):
            screen.wait_for(token(name), rect)
    screen.snapshot(f"puter-{label}-two-files-views")
    return explorer_rows


def type_at_text_end(screen, text, editor):
    # Clicking rendered file content, rather than the title or status, gives
    # the actual text area focus in either native window.
    text_point = screen.wait_for(r"ORIGINAL\s+UTF8", editor)
    screen.click(*text_point)
    screen.key("ctrl-end")
    screen.key("Return")
    screen.type(text)
    screen.wait_for(re.escape(text), editor)


def verify_concurrent_edit(screen, kept, winner, draft, explorer_rows, label):
    open_editor(screen, kept, VISIBLE_DASHBOARD_ROWS, LEFT_EDITOR)
    screen.wait_for(r"ORIGINAL\s+UTF8", LEFT_EDITOR)
    open_editor(screen, kept, explorer_rows, RIGHT_EDITOR)
    screen.wait_for(r"ORIGINAL\s+UTF8", RIGHT_EDITOR)
    screen.snapshot(f"puter-{label}-two-editor-versions")

    # Prepare both drafts while both editors still display the same version.
    type_at_text_end(screen, winner, LEFT_EDITOR)
    type_at_text_end(screen, draft, RIGHT_EDITOR)
    screen.click(*screen.wait_for(re.escape(winner), LEFT_EDITOR))
    screen.key("ctrl-s")
    screen.wait_for(SAVED, LEFT_EDITOR)
    screen.click(*screen.wait_for(re.escape(draft), RIGHT_EDITOR))
    screen.key("ctrl-s")
    screen.wait_for(CONFLICT, RIGHT_EDITOR)
    screen.wait_for(re.escape(draft), RIGHT_EDITOR)
    screen.wait_for(re.escape(winner), LEFT_EDITOR)
    screen.snapshot(f"puter-{label}-conflict-retains-draft")

    # Only the fixture's rejected text is discarded, after recording the UI
    # evidence. The accepted version is checked again after the outer relaunch.
    screen.click_text(BACK_TO_FILES, RIGHT_EDITOR)
    screen.click_text(DISCARD_AND_CLOSE, RIGHT_EDITOR)
    wait_absent(screen, DISCARD_AND_CLOSE, RIGHT_EDITOR)
    screen.click_text(BACK_TO_FILES, LEFT_EDITOR)
    wait_absent(screen, BACK_TO_FILES, LEFT_EDITOR)


def rename_and_trash(screen, original, renamed, kept, explorer_rows, label):
    screen.right_click(*screen.wait_for(token(original), VISIBLE_DASHBOARD_ROWS))
    screen.click_text(r"^(?:Rename|重\s*命\s*名)$", APP)
    screen.fill(renamed)
    screen.key("Return")
    row = screen.wait_for(token(renamed), VISIBLE_DASHBOARD_ROWS)
    screen.wait_for(token(renamed), explorer_rows)
    wait_absent(screen, token(original), explorer_rows)
    screen.snapshot(f"puter-{label}-rename-both-views")
    screen.right_click(*row)
    screen.click_text(r"^(?:Delete|Move to Trash|删\s*除|移\s*到\s*回\s*收\s*站)$", APP)
    for rect in (VISIBLE_DASHBOARD_ROWS, explorer_rows):
        wait_absent(screen, token(renamed), rect)
        screen.wait_for(token(kept), rect)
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
    headers = (480, 125, 1040, 170)
    if name == "list":
        screen.wait_for(list_headers, headers)
    else:
        wait_absent(screen, list_headers, headers)
    screen.wait_for(TRASH, (245, 330, 720, 690))


def set_view(screen, name):
    click_file_tool(screen, "view")
    options = {
        "grid": r"^(?:Grid|网\s*格)$",
        "list": r"^(?:List|列\s*表)$",
    }
    screen.click_text(options[name], (720, 96, 1040, 340))
    check_view(screen, name)


def reopen(screen, username, password, label):
    screen.wait_for(r"^Puter$", (240, 34, 1040, 90))
    screen.close_app("Puter")
    wait_absent(screen, r"^Puter$", (240, 34, 1040, 90))
    screen.snapshot(f"puter-{label}-closed")
    screen.open_app("Puter")
    screen.wait_for(r"^Puter$", (240, 34, 1040, 90))
    screen.wait_for(rf"(?:{FILES})|(?:{LOGIN_FIELD})|(?:{NEW_WINDOW})|Search apps|Add an app", APP, timeout=180)
    login = screen.find(LOGIN_FIELD, AUTH)
    if not login:
        expand_sidebar(screen)
    if login or not screen.find(token(username), ACCOUNT_NAME):
        if not login:
            log_out(screen)
        log_in(screen, username, password, label)
    files(screen, username)
    screen.snapshot(f"puter-{label}-reopened")


def check_trash(screen, names, label):
    screen.click_text(TRASH, (245, 330, 720, 690))
    screen.wait_for(TRASH, TOOLBAR)
    for name in names:
        screen.wait_for(token(name), FILE_ROWS)
    screen.snapshot(f"puter-{label}-trash")


def check_saved(screen, name, marker, stale):
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP, timeout=30)
    wait_absent(screen, re.escape(stale), APP)
    back_to_files(screen, name)


def run(screen):
    suffix = secrets.token_hex(3)
    username = f"guest{suffix}"
    alternate = f"again{suffix}"
    password = TEST_PASSWORD
    first = ("EVIDENCE-A", "SOURCE-A.txt", "KEPT-A.txt", "TRASH-A.txt", "PERSISTED ALPHA")
    second = ("EVIDENCE-B", "SOURCE-B.txt", "KEPT-B.txt", "TRASH-B.txt", "PERSISTED BRAVO")
    source = "\ufeffORIGINAL UTF8\r\n本机验收\r\n".encode("utf-8")
    seed_inputs(screen, {name: source for row in (first, second) for name in row[1:3]})

    try:
        screen.snapshot("puter-guest-original-start")
        register(screen, username, password, "round-1")
        log_out(screen, username)
        log_in(screen, username, password, "round-1")
        files(screen, username)

        for number, (folder, original, kept, trashed, marker) in enumerate((first, second), 1):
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
            upload(screen, original)
            check_download(screen, original, source)
            screen.snapshot(f"puter-{label}-download-verified")
            edit(screen, original, f"EDITED ROUND {number}", label)
            upload(screen, kept)
            explorer_rows = open_explorer(screen, folder, original, kept, label)
            draft = f"REJECTED DRAFT {number}"
            verify_concurrent_edit(screen, kept, marker, draft, explorer_rows, label)
            rename_and_trash(screen, original, trashed, kept, explorer_rows, label)
            mode = "grid" if number == 1 else "list"
            set_view(screen, mode)
            screen.snapshot(f"puter-{label}-{mode}")

            reopen(screen, username, password, label)
            check_view(screen, mode)
            open_folder(screen, first[0])
            check_saved(screen, first[2], first[4], "REJECTED DRAFT 1")
            if number == 2:
                open_folder(screen, second[0])
                check_saved(screen, second[2], second[4], "REJECTED DRAFT 2")
            check_trash(screen, [row[3] for row in (first, second)[:number]], label)
            print(f"PASS Puter guest round {number}: local account, exact download, editor conflict, live rename and Trash, and genuine close/reopen", flush=True)
    except Exception:
        screen.snapshot("puter-acceptance-failed")
        raise

    screen.snapshot("puter-two-rounds-evidence")

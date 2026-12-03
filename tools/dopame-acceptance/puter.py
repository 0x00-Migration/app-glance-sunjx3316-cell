"""Exercise the installed Puter app through the tester's visible desktop."""

import base64
import hashlib
import re
import secrets
import shlex
import time


APP = (240, 90, 1040, 690)
SIDEBAR = (248, 100, 500, 640)
USER_MENU = (245, 410, 600, 690)
AUTH = (405, 130, 885, 685)
TOOLBAR = (480, 90, 1040, 144)
FILE_ROWS = (480, 138, 1040, 650)
FILES = r"^(?:Files|文\s*件)$"
SIGNUP = r"Create (?:Free )?Account|Sign Up|创\s*建\s*(?:免\s*费\s*)?账\s*户|注\s*册"
LOCAL = r"Use a local account|使\s*用\s*本\s*机\s*账\s*[户号]"
LOGIN_FIELD = r"Email or Username|(?:电\s*子\s*)?邮\s*箱\s*或\s*用\s*户\s*名"
LOG_OUT = r"^(?:Log Out|Sign Out|退\s*出\s*(?:登\s*录)?)$"
TRASH = r"^(?:Trash|回\s*收\s*站)$"
BACK_TO_FILES = r"返\s*回\s*文\s*件"
SAVED = r"已\s*保\s*存"
FIXTURE_DIR = "/home/tester/puter-acceptance-inputs"


def token(text):
    return rf"(?<![\w-]){re.escape(text)}(?![\w-])"


def field(screen, label, value):
    # Puter's authentication labels are associated with their inputs.
    screen.click_text(label, AUTH)
    screen.fill(value)


def open_user_menu(screen, username=None):
    if username:
        screen.click_text(token(username), (245, 615, 505, 690))
    else:
        # Fresh Puter opens its Apps dashboard with a temporary account.
        screen.click(322, 650)
    screen.wait_for(LOG_OUT, USER_MENU)


def log_out(screen, username=None):
    open_user_menu(screen, username)
    screen.click_text(LOG_OUT, USER_MENU)
    time.sleep(1)
    if not screen.find(LOGIN_FIELD, AUTH):
        confirm = screen.find(
            r"^(?:Close Windows and Log Out|Log Out|Sign Out|仍\s*然\s*退\s*出|退\s*出\s*登\s*录)$",
            AUTH,
        )
        if confirm:
            screen.click(*confirm)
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
    field(screen, r"^(?:Password|密\s*码)$", password)
    field(screen, r"Confirm (?:your )?Password|确\s*认\s*密\s*码|再\s*次\s*输\s*入\s*密\s*码", password)
    screen.key("Return")
    screen.wait_for(token(username), (245, 600, 510, 690), timeout=70)
    screen.snapshot(f"puter-{label}-registered")


def log_in(screen, username, password, label):
    field(screen, LOGIN_FIELD, username)
    field(screen, r"^(?:Password|密\s*码)$", password)
    screen.key("Return")
    screen.wait_for(token(username), (245, 600, 510, 690), timeout=70)
    screen.snapshot(f"puter-{label}-signed-in")


def files(screen, username):
    screen.click_text(FILES, SIDEBAR)
    screen.wait_for(token(username), TOOLBAR)


def open_folder(screen, name):
    screen.double_click(*screen.wait_for(token(name), FILE_ROWS))
    screen.wait_for(token(name), TOOLBAR)


def new_folder(screen, name):
    # The view, create-folder and upload icons are the last three Files tools.
    screen.click(970, 112)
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
    screen.click(1011, 112)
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


def open_editor(screen, name):
    screen.double_click(*screen.wait_for(token(name), FILE_ROWS))
    screen.wait_for(BACK_TO_FILES, APP, timeout=40)


def back_to_files(screen, name):
    screen.click_text(BACK_TO_FILES, APP)
    screen.wait_for(token(name), FILE_ROWS)


def edit(screen, name, marker, label):
    open_editor(screen, name)
    screen.wait_for(r"ORIGINAL UTF8", APP)
    screen.click(420, 264)
    screen.key("ctrl-end")
    screen.key("Return")
    screen.type(marker)
    screen.key("ctrl-s")
    screen.wait_for(SAVED, (250, 145, 1010, 320), timeout=30)
    screen.wait_for(re.escape(marker), APP)
    screen.snapshot(f"puter-{label}-saved-editor")
    back_to_files(screen, name)
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP)
    back_to_files(screen, name)


def rename_and_trash(screen, original, renamed, label):
    screen.right_click(*screen.wait_for(token(original), FILE_ROWS))
    screen.click_text(r"^(?:Rename|重\s*命\s*名)$", APP)
    screen.fill(renamed)
    screen.key("Return")
    row = screen.wait_for(token(renamed), FILE_ROWS)
    screen.snapshot(f"puter-{label}-renamed")
    screen.right_click(*row)
    screen.click_text(r"^(?:Delete|Move to Trash|删\s*除|移\s*到\s*回\s*收\s*站)$", APP)
    wait_absent(screen, token(renamed), FILE_ROWS)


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
    screen.click(928, 112)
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
    screen.wait_for(rf"(?:{FILES})|(?:{LOGIN_FIELD})", APP, timeout=180)
    if not screen.find(token(username), (245, 600, 510, 690)):
        if not screen.find(LOGIN_FIELD, AUTH):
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


def check_saved(screen, name, marker):
    open_editor(screen, name)
    screen.wait_for(re.escape(marker), APP, timeout=30)
    back_to_files(screen, name)


def run(screen):
    suffix = secrets.token_hex(3)
    username = f"guest{suffix}"
    alternate = f"again{suffix}"
    password = f"LocalFiles123{suffix}"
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
            upload(screen, original)
            check_download(screen, original, source)
            screen.snapshot(f"puter-{label}-download-verified")
            edit(screen, original, f"EDITED ROUND {number}", label)
            rename_and_trash(screen, original, trashed, label)
            upload(screen, kept)
            edit(screen, kept, marker, f"{label}-retained")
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
            print(f"PASS Puter guest round {number}: offline account, Files, download bytes, editor, rename, Trash and genuine close/reopen", flush=True)
    except Exception:
        screen.snapshot("puter-acceptance-failed")
        raise

    # The exact released manifest declares a single top-level Puter window.
    # Browser tests create separate browser sessions, which cannot certify this
    # guest's visible cross-window flow. Report only what was observed above.
    screen.snapshot("puter-two-rounds-evidence")
    raise AssertionError("Puter guest cross-window conflict and synchronization remain unverified on this single-window package")

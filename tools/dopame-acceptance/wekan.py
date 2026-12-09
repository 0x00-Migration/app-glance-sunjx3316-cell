"""Confirm the installed WeKan's two rounds with the real desktop controls."""

import re
import time
from pathlib import Path


APP = (0, 66, 1280, 797)
AUTH = (445, 105, 835, 747)
AUTH_HEADING = (445, 105, 835, 510)
TOOLBAR = (0, 63, 1280, 155)
BOARD_TITLE = (80, 79, 193, 110)
PASSWORD = "DopameQA-202612!"
PRIMARY = "dopamecheck"
SECONDARY = "dopameother"
BOARD = "Offline Review"
SECOND_BOARD = "Second Board"
THEME_SAMPLE = (900, 67, 990, 95)
PRIMARY_BUTTON = (33, 102, 148)
FIXTURE_LABEL_COLOR = (60, 181, 0)
CARD_PANEL = (438, 124, 1030, 705)
CARD_CAPTION = (477, 87, 650, 131)
MOVED_CARD_BADGES = (239, 316, 435, 650)
DATE_VALUE = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+16|16\s*日|16[/.-]\d|\d[/.-]16"
SIGN_IN = r"^Sign In$|^登\s*[录陸]$"
LOGIN_NAME = r"Username or email|用\s*户\s*名\s*或\s*(?:电\s*子\s*)?邮\s*箱"
REGISTER_LINK = r"(Register|Create Account|注\s*册)$"
LOGIN_REQUIRED = r"\bbe\s+logged\s+in\b|(?:必\s*须|请)\s*(?:先\s*)?登\s*录"
SIGN_IN_LINK = r"(?:Sign In|Log In|登\s*录)\s*$"
ADD_BOARD = r"Add (a )?Board|添\s*加\s*看\s*板|新\s*(?:增|建)\s*看\s*板"
SUBMIT = r"^(Add|Create|Save|添\s*加|新\s*增|创\s*建|保\s*存|确\s*定)$"
SIGN_UP = r"^(Create Account|创\s*建\s*账\s*户)$"


def text(value):
    return r"(?<!\w)" + re.escape(value) + r"(?!\w)"


def board_title(value):
    # Each fixture title starts with a different word. The original toolbar
    # uses a small typeface, so read the distinct beginning in its own area.
    return text(value.split(maxsplit=1)[0])


def fixture_card(role, suffix):
    # The second board has one distinct card for each role.
    if suffix == "Second":
        return role.upper()
    return f"{role} {suffix}"


def card_name(title):
    if title == "REVIEW":
        # The old image's narrow card font can read the last W as N or K.
        return r"(?<!\w)REVIE[WNK](?!\w)"
    return text(title)


def place_window(screen):
    # December may open the wide package at x=240. Move the native window
    # into the work area while keeping its titlebar available for close checks.
    title = screen.find(r"^WeKan(?:\s*[-–]\s*.+)?$", (755, 48, 1220, 96))
    if title:
        screen.drag(title, (640, 46))


def register(screen, account):
    place_window(screen)
    screen.wait_for(LOGIN_NAME, AUTH, timeout=90)
    for _ in range(4):
        link = screen.find(REGISTER_LINK, AUTH)
        if link:
            screen.click(*link)
            break
        screen.scroll(789, 625, 3)
        time.sleep(1)
    else:
        # The native window can clip the form under its fold. Tabbing
        # through the original form makes its next link visible.
        screen.click_text(LOGIN_NAME, AUTH)
        for _ in range(8):
            screen.key("Tab")
            link = screen.find(REGISTER_LINK, AUTH)
            if link:
                screen.click(*link)
                break
        else:
            raise AssertionError("The normal WeKan registration link could not be reached.")
    screen.snapshot("wekan-register-" + account)
    _, y = screen.wait_for(SIGN_UP, AUTH_HEADING)
    # The four real form fields are visible at these offsets below the
    # heading in the installed original form, regardless of its scroll offset.
    screen.click(632, y + 87)
    screen.fill(account)
    screen.click(632, y + 165)
    screen.key("ctrl-a")
    screen.type(account)
    screen.key("shift-2")
    screen.type("example.invalid")
    for offset in (241, 318):
        screen.click(632, y + offset)
        screen.key("ctrl-a")
        screen.type_password(PASSWORD)
    screen.key("Return")
    time.sleep(8)
    if screen.find(SIGN_UP, AUTH_HEADING):
        screen.scroll(789, 625, 4)
        screen.click_text(r"^(Register|Create Account|注\s*册|创\s*建\s*账\s*户)$",
                          (480, y + 337, 808, min(747, y + 436)), timeout=15)
    screen.wait_for(ADD_BOARD, APP, timeout=120)
    screen.snapshot("wekan-registered-" + account)


def login(screen, account):
    _, y = screen.wait_for(SIGN_IN, AUTH_HEADING)
    screen.click(632, y + 114)
    screen.fill(account)
    screen.click(632, y + 191)
    screen.key("ctrl-a")
    screen.type_password(PASSWORD)
    button_area = (500, y + 225, 784, min(710, y + 330))
    submit = screen.filled_button(button_area, PRIMARY_BUTTON, min_width=110)
    screen.press(*(submit or screen.wait_for(SIGN_IN, button_area)))
    screen.wait_for(ADD_BOARD, APP, timeout=120)
    screen.snapshot(f"wekan-signed-in-{account}")


def logout(screen, account):
    account_area = (1100, 66, 1280, 170)
    # The member button wraps onto a second row when the board adds controls.
    x, y = screen.wait_for(text(account), account_area, timeout=12)
    screen.press(x, y)
    screen.wait_for(r"^Member Settings$|成\s*员\s*设\s*置|显\s*示\s*我\s*的\s*依\s*赖\s*关\s*系", timeout=18)
    # Focus the menu's content before using its vertical scroll area. The
    # single-session action is below the account and board navigation links.
    signout = r"^(?:Log Out|Sign Out|退\s*出(?:\s*登\s*录)?|注\s*销)$"
    menu = (85, 130, 1209, 699)
    for attempt in range(8):
        choice = screen.find(signout, menu)
        if choice:
            screen.snapshot(f"wekan-signout-menu-{account}")
            screen.press(*choice)
            break
        if attempt == 0:
            screen.press(1115, 147)
            screen.key("end")
        screen.scroll(1090, 569, 10)
    else:
        screen.snapshot(f"wekan-signout-menu-{account}")
        raise AssertionError("The original single-session WeKan logout is not visible in Member Settings.")
    screen.wait_for(LOGIN_NAME, AUTH, timeout=120)
    screen.snapshot(f"wekan-signed-out-{account}")


def go_to_boards(screen):
    # The original board overview link stays on the row with the board title.
    _, y = screen.wait_for(rf"{board_title(BOARD)}|{board_title(SECOND_BOARD)}", BOARD_TITLE, timeout=12)
    screen.press(30, y)
    screen.wait_for(ADD_BOARD, APP, 120)


def enter_board(screen, board=BOARD):
    if not screen.find(board_title(board), BOARD_TITLE):
        screen.click_text(text(board), (268, 226, 1268, 704), timeout=60)
        screen.wait_for(board_title(board), BOARD_TITLE, timeout=75)


def create_board(screen, name):
    screen.click_text(ADD_BOARD, APP)
    # The pinned template autofocuses its textarea. Its blue confirm button
    # is 282px below the dialog heading and may not be legible to OCR.
    x, y = screen.wait_for(r"Create Board|创\s*建\s*看\s*板", APP, timeout=15)
    screen.fill(name)
    screen.wait_for(text(name), (max(0, x - 30), y + 45, min(1280, x + 300), y + 160), timeout=15)
    screen.press(x + 24, y + 281)
    screen.wait_for(board_title(name), BOARD_TITLE, 75)
    screen.snapshot("wekan-board-" + name.lower().replace(" ", "-"))


def add_list(screen, name):
    # This toolbar action opens and focuses WeKan's original list composer.
    add = r"Add (?:a )?List|添\s*加\s*列\s*表"
    actions = (14, 310, 1270, 479)
    label = name.lower().replace(" ", "-")
    action = screen.find(add, (1015, 80, 1095, 117))
    screen.press(*(action or (1056, 96)))
    time.sleep(1)
    screen.snapshot("wekan-list-first-press-" + label)
    if screen.filled_button(actions, PRIMARY_BUTTON) is None:
        raise AssertionError("The original list form did not appear after the toolbar click")
    screen.fill(name)
    confirm = screen.filled_button(actions, PRIMARY_BUTTON)
    if confirm is None:
        raise AssertionError("The original list form did not display its Save button")
    screen.press(*confirm)
    time.sleep(1)
    if remaining_form := screen.filled_button(actions, PRIMARY_BUTTON):
        # Close the empty composer so it does not shift the saved heading out
        # of the normal two-column layout.
        screen.press(remaining_form[0] + 77, remaining_form[1])
    screen.wait_for(text(name), (8, 238, 1270, 268), 32)
    screen.snapshot("wekan-list-submitted-" + label)
    screen.snapshot("wekan-list-created-" + label)


def column_region(screen, column, timeout=30):
    x, y = screen.wait_for(text(column), (0, 238, 1280, 268), timeout=timeout)
    left = 220 * (x // 220)
    return (left, y + 12, min(1280, left + 219), 710)


def add_card(screen, column, title):
    rect = column_region(screen, column)
    composer = screen.find(r"Add (a )?Card|添\s*加\s*卡\s*片|新\s*增\s*卡\s*片", rect)
    screen.press(*(composer or (rect[0] + 62, 318)))
    # WeKan's card composer focuses an unlabeled freeform textarea.
    time.sleep(0.5)
    screen.fill(title)
    action = screen.filled_button(rect, PRIMARY_BUTTON, min_width=45) or screen.wait_for(SUBMIT, rect)
    screen.press(*action)
    screen.wait_for(card_name(title), rect)
    screen.key("Escape")


def board_window(screen, board):
    before = screen.app_windows("WeKan")
    if len(before) != 1:
        raise AssertionError("WeKan must have exactly one original native window before creating the second.")
    main = next(iter(before))
    action = screen.find(r"^New Window$|^新\s*窗\s*口$", (848, 78, 1170, 112))
    screen.press(*(action or (985, 96)))
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        opened = screen.app_windows("WeKan") - before
        if len(opened) == 1:
            break
        time.sleep(1)
    else:
        raise AssertionError("The shell did not report a second WeKan window.")
    companion = next(iter(opened))
    wait_for_board_window(screen, companion, board, companion=True)
    screen.snapshot("wekan-second-native-window")
    print(f"WeKan native pair main={main}, companion={companion}", flush=True)
    return main, companion


def wait_for_board_window(screen, window, board, companion, timeout=65):
    deadline = time.monotonic() + timeout
    label = r"Main Window|主\s*窗\s*口" if companion else r"New Window|新\s*窗\s*口"
    inbox = {BOARD: "Inbox First", SECOND_BOARD: "Inbox Second"}[board]
    inbox_area = (8, 216, 218, 299)
    while time.monotonic() < deadline:
        marked = screen.find(label, (850, 80, 1170, 142))
        if marked and screen.find(text(inbox), inbox_area):
            focus = screen.focused_app_window("WeKan")
            print(f"WeKan native window {window} verified by its distinct visible toolbar (desktop focus record: {focus}).", flush=True)
            break
        time.sleep(1)
    else:
        screen.snapshot(f"wekan-native-focus-missing-{window}")
        raise AssertionError(f"WeKan window {window} did not show both its toolbar and the {inbox!r} list.")
    place_window(screen)
    screen.wait_for(text(inbox), inbox_area, 45)


def focus_main_window(screen, target, board):
    action = screen.find(r"Main Window|主\s*窗\s*口", (850, 78, 1170, 142))
    if action:
        screen.press(*action)
        try:
            wait_for_board_window(screen, target, board, companion=False, timeout=5)
            return
        except AssertionError:
            pass
    # The actual native yellow frame button returns to the other open
    # application window without reloading either board document.
    caption = screen.find(r"WeKan\s*[-–]\s*(?:Board Window|看\s*板\s*窗\s*口)", (0, 35, 1280, 120))
    if caption:
        from PIL import Image
        with Image.open(screen.last_screen) as frame:
            pixels = frame.convert("RGB").load()
            for y in range(caption[1] - 10, caption[1] + 11):
                for x in range(max(0, 2 * caption[0] - 1280), caption[0] - 40):
                    r, g, b = pixels[x, y]
                    ry, gy, by = pixels[x + 20, y]
                    rg, gg, bg = pixels[x + 40, y]
                    if r > 200 and r - g > 65 and r - b > 65 and ry > 190 and gy > 130 and by < 150 and gg > rg + 35 and gg > bg + 35:
                        screen.press(x + 20, y)
                        wait_for_board_window(screen, target, board, companion=False, timeout=18)
                        return
    screen.key("alt-tab")
    wait_for_board_window(screen, target, board, companion=False, timeout=18)


def card_text(screen, pattern, rect=(453, 136, 948, 622)):
    # The details card scrolls independently from the surrounding board.
    screen.scroll(945, 520, -68)
    for _ in range(16):
        if point := screen.find(pattern, rect):
            return point
        screen.scroll(945, 520, 7)
        time.sleep(0.2)
    # Check the final scroll position after the details finish rendering.
    return screen.wait_for(pattern, rect, timeout=18)


def card_submit(screen, top, bottom, pattern):
    rect = (458, top, 949, min(703, bottom))
    action = screen.filled_button(rect, PRIMARY_BUTTON, min_width=44) or screen.wait_for(pattern, rect, 15)
    screen.press(*action)


def open_card_popover(screen, point, choice, rect):
    screen.press(*point)
    screen.move(902, 245)
    time.sleep(0.5)
    x, y = point
    screen.snapshot(f"wekan-pointer-away-{x}-{y}")
    if screen.find(choice, rect):
        return
    ring = (x - 17, y - 16, x + 18, y + 16)
    for _ in range(42):
        if screen.has_keyboard_focus(ring):
            screen.snapshot(f"wekan-keyboard-focus-{x}-{y}")
            screen.key("Return")
            return
        screen.key("Tab")


def add_card_label(screen, suffix):
    label = "Label " + suffix
    create_label = r"Create Label|Add Label|(?:创\s*建|添\s*加|新\s*增|新\s*建)\s*(?:一\s*个\s*|新\s*)?标\s*签"
    open_card_popover(screen, (477, 208), create_label, CARD_PANEL)
    screen.snapshot(f"wekan-{suffix.lower()}-label-menu")
    screen.click_text(create_label, CARD_PANEL, timeout=16)
    form = (461, 149, 819, 244)
    if not screen.has_keyboard_focus(form, minimum=105):
        screen.press(522, 181)
    if not screen.has_keyboard_focus(form, minimum=105):
        raise AssertionError("The original label name field did not focus")
    screen.fill(label)
    screen.press(550, 286)
    create = screen.filled_button((468, 597, 647, 656), PRIMARY_BUTTON, min_width=60)
    if create is None:
        raise AssertionError("The original label editor did not display its create button")
    screen.press(*create)
    time.sleep(0.8)
    screen.snapshot(f"wekan-{suffix.lower()}-label-created")
    choices = (466, 142, 818, 194)
    choice = screen.find(text(label), choices) or screen.filled_button(
        choices, FIXTURE_LABEL_COLOR, min_width=95,
    )
    if choice is None:
        raise AssertionError("The new named label was absent from the original label menu")
    screen.press(*choice)
    screen.press(903, 249)
    verify_card_label(screen, label)


def verify_card_label(screen, label):
    # These clean fixture boards have just one named bright-green label.
    # On this old guest OCR can miss tiny black text on the visible pill.
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if screen.find(text(label), MOVED_CARD_BADGES) or screen.has_color(
            MOVED_CARD_BADGES, FIXTURE_LABEL_COLOR, 350,
        ):
            return
        time.sleep(0.5)
    raise AssertionError(f"The original card did not display the applied {label}")


def add_due_date(screen, suffix):
    day = r"(?<!\d)16(?!\d)"
    screen.press(784, 311)
    time.sleep(0.5)
    save_rect = (441, 566, 836, 619)
    if screen.filled_button(save_rect, PRIMARY_BUTTON, min_width=220) is None:
        open_card_popover(screen, (784, 311), r"截\s*止\s*日\s*期|Due Date", (449, 84, 648, 122))
    screen.snapshot(f"wekan-{suffix.lower()}-due-menu")
    save = screen.filled_button(save_rect, PRIMARY_BUTTON, min_width=220)
    if save is None:
        raise AssertionError("The original calendar's Save button did not display")
    date = screen.find(day, (470, 217, 816, 430))
    screen.press(*(date or (589, 325)))
    screen.press(*save)
    card_text(screen, DATE_VALUE)


def add_checklist(screen, suffix):
    checklist = "Checklist " + suffix
    _, y = card_text(screen, r"Checklist(?:s)?|清\s*单", (470, 135, 630, 564))
    screen.snapshot(f"wekan-{suffix.lower()}-checklist-location")
    plus = screen.gray_plus((463, y + 20, 518, min(705, y + 76)))
    px, py = plus or (484, y + 36)
    print(f"Checklist plus guest coordinates {px},{py}", flush=True)
    screen.press(px, py)
    time.sleep(0.8)
    screen.snapshot(f"wekan-{suffix.lower()}-checklist-activated")
    focus_area = (454, min(704, y + 8), 943, min(705, y + 175))
    actions = (458, y + 45, 700, min(705, y + 230))
    save = screen.filled_button(actions, PRIMARY_BUTTON, min_width=57)
    if save is None and screen.has_keyboard_focus(focus_area, minimum=105):
        screen.scroll(850, 598, 8)
        save = screen.filled_button((458, max(145, y - 220), 700, 705), PRIMARY_BUTTON, min_width=57)
    if save is None:
        raise AssertionError("A real mouse click did not open the original checklist editor and Save button")
    if not screen.has_keyboard_focus(focus_area, minimum=105):
        screen.press(635, save[1] - 45)
    if not screen.has_keyboard_focus(focus_area, minimum=105):
        raise AssertionError("The original checklist text area did not take keyboard focus")
    screen.fill(checklist)
    screen.snapshot(f"wekan-{suffix.lower()}-checklist-form")
    screen.press(*save)
    card_text(screen, text(checklist))


def post_comment(screen, suffix):
    comment = "Comment " + suffix
    _, y = card_text(screen, r"Comments|评\s*论", (470, 135, 630, 555))
    screen.snapshot(f"wekan-{suffix.lower()}-comment-location")
    focus_area = (453, min(704, y + 8), 946, min(705, y + 180))
    for offset in (54, 75, 96):
        screen.press(607, y + offset)
        time.sleep(0.3)
        if screen.has_keyboard_focus(focus_area, minimum=105):
            break
    else:
        raise AssertionError("The original comment text area did not take keyboard focus")
    screen.fill(comment)
    screen.snapshot(f"wekan-{suffix.lower()}-comment-form")
    card_submit(screen, y + 31, y + 190, r"^(Send|Add|Comment|保存|发送|评论|添加)$")
    verify_comment(screen, comment)


def verify_comment(screen, comment):
    # A submitted comment is rendered below the composer after it collapses.
    # Scan the card instead of relying on a single burst of wheel events.
    card_text(screen, text(comment), (479, 133, 938, 699))


def attach_image(screen, suffix):
    filename = f"proof-{suffix.lower()}.png"
    heading = r"Attachments|附\s*件"
    heading_area = (470, 88, 630, 564)
    computer = r"Computer|本\s*机|电\s*脑|从\s*设\s*备"
    attachment_source = r"Attachment Source|Attach from|附\s*件\s*来\s*源"
    menu_rect = (438, 86, 1140, 705)
    _, y = card_text(screen, heading, heading_area)
    screen.snapshot(f"wekan-{suffix.lower()}-attachment-location")
    for _ in range(4):
        # Taking focus can scroll the button down on the first press.
        plus = screen.gray_plus((454, y + 18, 487, y + 66))
        screen.press(*(plus or (470, y + 42)))
        time.sleep(0.7)
        if choice := screen.find(computer, menu_rect):
            break
        if source := screen.find(attachment_source, menu_rect):
            # The local file choice is the first row of the original menu.
            choice = (source[0] + 15, source[1] + 55)
            break
        if position := screen.find(heading, heading_area):
            _, y = position
    else:
        choice = screen.wait_for(computer, menu_rect, timeout=10)
    screen.snapshot(f"wekan-{suffix.lower()}-attachment-menu")
    screen.press(*choice)
    screen.choose_download(filename, ("proof-first.png", "proof-second.png"))
    started = time.monotonic()
    try:
        verify_attachment(screen, filename)
    finally:
        print(f"WeKan upload and preview, {filename}: {time.monotonic() - started:.1f}s", flush=True)


def verify_attachment(screen, filename):
    _, y = card_text(screen, text(filename))
    fixture = Path("candidate/scripts/fixtures/board-proof.png")
    if screen.wait_for_cover(fixture, CARD_PANEL, timeout=8, optional=True):
        return
    # The compact attachment tile shows an extension badge. Opening that same
    # card attachment must still render the three blue columns.
    screen.press(479, y + 12)
    screen.wait_for_cover(fixture, APP)
    screen.snapshot("wekan-preview-" + Path(filename).stem)
    screen.key("Escape")


def author_card_details(screen, card, suffix):
    errors = []
    for name, operation in (("label", add_card_label), ("due-date", add_due_date),
                            ("checklist", add_checklist), ("comment", post_comment), ("attachment", attach_image)):
        try:
            operation(screen, suffix)
            screen.snapshot(f"wekan-{suffix.lower()}-card-{name}-verified")
            print(f"PASS WeKan visible {name} for {card}", flush=True)
        except Exception as error:
            errors.append(name)
            screen.snapshot(f"wekan-{suffix.lower()}-card-{name}-incomplete")
            print(f"WeKan card {name}: {error}", flush=True)
            screen.key("Escape")
            screen.scroll(945, 520, -68)
            if not screen.find(card_name(card), CARD_CAPTION):
                open_card_details(screen, card, suffix)
    if errors:
        raise AssertionError("Incomplete WeKan card detail checks: " + ", ".join(errors))


def open_card_details(screen, card, suffix):
    if screen.has_color((441, 180, 456, 605), (247, 247, 247), 350):
        screen.scroll(945, 520, -68)
        if screen.find(card_name(card), CARD_CAPTION):
            return
    point = screen.wait_for(card_name(card), column_region(screen, "Done " + suffix), 25)
    screen.press(*point)
    screen.wait_for(card_name(card), CARD_CAPTION, 18)


def close_card_details(screen, card):
    edge = (441, 180, 456, 605)
    for _ in range(8):
        if not screen.has_color(edge, (247, 247, 247), 350):
            return
        # The first Escape can close an attachment preview or the focused
        # editor. Keep the same detail pane in view until it actually closes.
        screen.key("Escape")
        time.sleep(0.7)
        if not screen.has_color(edge, (247, 247, 247), 350):
            return
        if title := screen.find(card_name(card), CARD_CAPTION):
            screen.press(926, title[1])
            time.sleep(0.6)
        else:
            screen.press(1050, 630)
            screen.scroll(945, 520, -48)
    raise AssertionError("The visible original card details did not close")


def check_details(screen, card, suffix, authoring):
    open_card_details(screen, card, suffix)
    if authoring:
        screen.snapshot(f"wekan-{suffix.lower()}-card-details-open")
        author_card_details(screen, card, suffix)
        close_card_details(screen, card)
        return
    comment = "Comment " + suffix
    checklist = "Checklist " + suffix
    label = "Label " + suffix
    filename = f"proof-{suffix.lower()}.png"
    verify_card_label(screen, label)
    card_text(screen, DATE_VALUE)
    card_text(screen, text(checklist))
    verify_comment(screen, comment)
    screen.snapshot(f"wekan-{suffix.lower()}-comment-after-reopen")
    verify_attachment(screen, filename)
    screen.snapshot(f"wekan-{suffix.lower()}-details-reopened")
    screen.snapshot(f"wekan-{suffix.lower()}-attachment-reopened")
    close_card_details(screen, card)


def test_filter(screen, suffix):
    mark = "Label " + suffix
    review = card_name(fixture_card("Review", suffix))
    control = card_name(fixture_card("Control", suffix))
    cards = (232, 301, 435, 699)
    side = (871, 180, 1275, 703)
    # Both fixture titles leave x=777 inside the board toolbar's Filter button.
    screen.press(777, 104)
    time.sleep(0.5)
    screen.snapshot(f"wekan-{suffix.lower()}-label-filter-open")
    def label_option():
        return screen.find(text(mark), side) or screen.filled_button(side, FIXTURE_LABEL_COLOR, min_width=9)

    for attempt in range(12):
        if option := label_option():
            break
        # Use the panel body for the wheel, and the visible track for page steps.
        if attempt in (3, 7):
            screen.press(1275, 552)
        else:
            screen.scroll(1217, 548, 3)
        if attempt == 2:
            screen.snapshot(f"wekan-{suffix.lower()}-label-filter-scrolled")
    else:
        raise AssertionError("The original filter sidebar never displayed the saved label")
    screen.press(*option)
    screen.wait_for(review, cards)
    if screen.find(control, cards):
        raise AssertionError("The unlabelled comparison card survived inclusive filtering.")
    screen.press(*(label_option() or option))
    screen.wait_for(control, cards)
    if screen.find(review, cards):
        raise AssertionError("The labelled card survived an exclusion filter.")
    screen.press(*(label_option() or option))
    screen.wait_for(review, cards)
    screen.wait_for(control, cards)
    screen.snapshot(f"wekan-{suffix.lower()}-label-filter-verified")
    # Return to the sidebar's home view. Closing and reopening the sidebar
    # retains its previous filter view and scroll position.
    screen.press(880, 213)
    print(f"PASS WeKan visible label filter includes, excludes, and clears {mark}", flush=True)


def round_board(screen, board, suffix):
    todo, done = f"Inbox {suffix}", f"Done {suffix}"
    review = fixture_card("Review", suffix)
    control = fixture_card("Control", suffix)
    add_list(screen, todo)
    add_list(screen, done)
    add_card(screen, done, control)
    main, companion = board_window(screen, board)
    add_card(screen, todo, review)
    screen.snapshot(f"wekan-{suffix.lower()}-second-window-new-card")
    start = screen.wait_for(card_name(review), column_region(screen, todo))
    x, y = screen.wait_for(card_name(control), column_region(screen, done))
    screen.drag(start, (x, y + 32))
    screen.wait_for(card_name(review), column_region(screen, done), 45)
    screen.snapshot(f"wekan-{suffix.lower()}-second-window-moved-card")
    focus_main_window(screen, main, board)
    if screen.app_windows("WeKan") != {main, companion}:
        raise AssertionError("Both native windows must remain open when reading synchronized cards.")
    screen.wait_for(card_name(review), column_region(screen, done), 45)
    if screen.find(card_name(review), column_region(screen, todo)):
        raise AssertionError("The main window still shows the moved card in the source column.")
    screen.snapshot(f"wekan-{suffix.lower()}-main-window-synchronized")
    print("PASS WeKan live native card creation and movement without refreshing either window", flush=True)
    try:
        check_details(screen, review, suffix, authoring=True)
    except Exception:
        # A separate detail can fail while the applied label still supports a
        # real filter and the board can independently persist its settings.
        try:
            close_card_details(screen, review)
            screen.snapshot(f"wekan-{suffix.lower()}-filter-before-independent-check")
            test_filter(screen, suffix)
            print(f"PASS WeKan independent label filter for {board}", flush=True)
            set_board_color(screen)
            print(f"PASS WeKan independent board color for {board}", flush=True)
        except Exception as evidence_error:
            print(f"WeKan independent filter/settings stopped: {evidence_error}", flush=True)
        raise
    test_filter(screen, suffix)


def set_board_color(screen):
    prior = screen.dominant_color(THEME_SAMPLE)
    side = (865, 188, 1185, 542)
    settings = r"Board Settings|Board Menu|看\s*板\s*设\s*置"
    screen.snapshot("wekan-board-settings-menu")
    screen.click_text(settings, side, timeout=20)
    screen.snapshot("wekan-board-color-entry")
    screen.click_text(r"Change Colou?r|(?:更\s*[改换]|修\s*改|改\s*变)\s*(?:看\s*板\s*)?(?:背\s*景\s*)?颜\s*色", APP)
    swatch = screen.find(r"wisteria", APP) or screen.filled_button((150, 151, 1275, 676), (142, 68, 173), min_width=19)
    if swatch is None:
        raise AssertionError("WeKan did not show the selected named purple swatch")
    screen.press(*swatch)
    time.sleep(1)
    expected = screen.dominant_color(THEME_SAMPLE)
    if expected == prior:
        raise AssertionError("The WeKan board colour did not change when the menu action ran.")
    screen.snapshot("wekan-theme-before-close")
    print("PASS WeKan board color changed in the original settings menu", flush=True)
    return expected


def reopen(screen, boards):
    screen.close_app("WeKan")
    screen.open_app("WeKan")
    check_saved_boards(screen, boards)


def return_to_sign_in(screen):
    screen.snapshot("wekan-account-resume-rejected")
    screen.click_text(REGISTER_LINK, AUTH)
    screen.wait_for(SIGN_UP, AUTH_HEADING, 30)
    for _ in range(5):
        if sign_in := screen.find(SIGN_IN_LINK, AUTH):
            screen.press(*sign_in)
            screen.wait_for(LOGIN_NAME, AUTH, 50)
            screen.snapshot("wekan-original-sign-in-recovered")
            return
        screen.scroll(789, 625, 3)
        time.sleep(1)
    raise AssertionError("WeKan did not expose Sign In from its registration page")


def check_saved_boards(screen, boards, startup_timeout=180, column_timeout=30):
    screen.wait_for(rf"(?:{ADD_BOARD})|(?:{LOGIN_NAME})|(?:{LOGIN_REQUIRED})|(?:{board_title(BOARD)})|(?:{board_title(SECOND_BOARD)})", APP, startup_timeout)
    place_window(screen)
    if screen.find(LOGIN_REQUIRED, AUTH) and not screen.find(LOGIN_NAME, AUTH):
        return_to_sign_in(screen)
    retained_login = not bool(screen.find(LOGIN_NAME, AUTH))
    if not retained_login:
        login(screen, PRIMARY)
    for index, (board, suffix, expected_theme) in enumerate(boards):
        other = SECOND_BOARD if board == BOARD else BOARD
        if index or screen.find(board_title(other), BOARD_TITLE):
            go_to_boards(screen)
        enter_board(screen, board)
        if screen.dominant_color(THEME_SAMPLE) != expected_theme:
            raise AssertionError(f"The saved WeKan colour changed after closing all windows for {board}.")
        done = column_region(screen, "Done " + suffix, timeout=column_timeout)
        review = fixture_card("Review", suffix)
        screen.wait_for(card_name(review), done, 45)
        screen.wait_for(card_name(fixture_card("Control", suffix)), done, 45)
        if screen.find(card_name(review), column_region(screen, "Inbox " + suffix)):
            raise AssertionError(f"The moved WeKan card returned to its previous list for {board}.")
        check_details(screen, review, suffix, authoring=False)
        screen.snapshot(f"wekan-after-reopen-{suffix.lower()}")
    return retained_login


def verify_first_round_readback(screen):
    created = [
        (board, suffix) for board, suffix in ((BOARD, "First"), (SECOND_BOARD, "Second"))
        if (screen.evidence / ("wekan-board-" + board.lower().replace(" ", "-") + ".png")).exists()
    ]
    if not created:
        return
    board, suffix = created[-1]
    screen.close_app("WeKan")
    screen.open_app("WeKan")
    screen.wait_for(rf"(?:{ADD_BOARD})|(?:{LOGIN_NAME})|(?:{board_title(board)})", APP, 150)
    place_window(screen)
    if screen.find(LOGIN_NAME, AUTH):
        login(screen, PRIMARY)
    enter_board(screen, board)
    for title in ("Inbox " + suffix, "Done " + suffix):
        name = title.lower().replace(" ", "-")
        if (screen.evidence / f"wekan-list-submitted-{name}.png").exists():
            column_region(screen, title)
    if (screen.evidence / f"wekan-{suffix.lower()}-second-window-moved-card.png").exists():
        review = card_name(fixture_card("Review", suffix))
        screen.wait_for(review, column_region(screen, "Done " + suffix), 25)
        if screen.find(review, column_region(screen, "Inbox " + suffix)):
            raise AssertionError("The moved card returned to its previous list after restart")
    screen.snapshot("wekan-board-survived-app-restart")
    print("PASS WeKan independent restart: original named board and the lists verified during its creation", flush=True)


def record_upload_connections(screen, phase):
    try:
        summary = screen.guest_command(
            r"""journalctl -b --no-pager -o cat | awk '
            /\/sockjs\// && /Connector has been disconnected/ { polling++ }
            /Connector has been disconnected/ { disconnected++ }
            END { printf "Connector failures: %d total, %d on SockJS\n", disconnected, polling }'"""
        ).strip()
    except Exception as error:
        print(f"WeKan journal summary unavailable: {error}", flush=True)
        return
    (screen.evidence / f"wekan-connector-{phase}.txt").write_text(summary + "\n", encoding="utf-8")
    print(f"WeKan journal {phase}: {summary}", flush=True)


def run(screen):
    register(screen, PRIMARY)
    create_board(screen, BOARD)
    round_board(screen, BOARD, "First")
    first = (BOARD, "First", set_board_color(screen))
    reopen(screen, [first])
    print("PASS WeKan guest round 1/2: visible core, live windows, and data and settings after close/reopen", flush=True)
    record_upload_connections(screen, "round-1")
    go_to_boards(screen)
    logout(screen, PRIMARY)
    login(screen, PRIMARY)
    enter_board(screen)
    screen.wait_for(text("Review First"), column_region(screen, "Done First"))
    go_to_boards(screen)
    logout(screen, PRIMARY)
    register(screen, SECONDARY)
    logout(screen, SECONDARY)
    login(screen, PRIMARY)
    create_board(screen, SECOND_BOARD)
    round_board(screen, SECOND_BOARD, "Second")
    second = (SECOND_BOARD, "Second", set_board_color(screen))
    reopen(screen, [second, first])
    print("PASS WeKan guest round 2/2: visible core, live windows, and both boards after close/reopen", flush=True)
    return [second, first]


def run_on_fresh_guest(screen, round_number):
    board, suffix = {1: (BOARD, "First"), 2: (SECOND_BOARD, "Second")}[round_number]
    register(screen, PRIMARY)
    login_failure = None
    try:
        logout(screen, PRIMARY)
        login(screen, PRIMARY)
    except AssertionError as error:
        login_failure = error
        print(f"WeKan separate sign-out and password sign-in check: {error}", flush=True)
        if screen.find(r"Member Settings|成\s*员\s*设\s*置", (40, 84, 320, 130)):
            screen.press(1215, 107)
        screen.wait_for(ADD_BOARD, APP, timeout=8)
    create_board(screen, board)
    round_board(screen, board, suffix)
    boards = [(board, suffix, set_board_color(screen))]
    reopen(screen, boards)
    if login_failure:
        raise login_failure
    print(f"PASS WeKan guest round {round_number}/2: visible core, live windows, and data and settings after close/reopen on an independent clean guest", flush=True)
    return boards


def verify_after_guest_reboot(screen, boards):
    # After login the desktop can draw its dock before the launcher accepts
    # input. Confirm that the application window really opened.
    for attempt in range(3):
        screen.key("Escape")
        screen.open_app("WeKan")
        try:
            screen.wait_for(r"^WeKan$", (470, 35, 810, 66), timeout=65)
        except AssertionError:
            if attempt == 2:
                raise
        else:
            break
    # A cold guest can show the board header before Meteor finishes loading its lists.
    retained_login = check_saved_boards(screen, boards, startup_timeout=300, column_timeout=110)
    screen.snapshot("wekan-board-after-guest-reboot")
    print(f"PASS WeKan guest reboot: board, card position, details and settings persisted, signed-in session retained: {retained_login}", flush=True)

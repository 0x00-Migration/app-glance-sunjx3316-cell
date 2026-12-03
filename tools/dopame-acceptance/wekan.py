"""Confirm the installed WeKan's two rounds with the real desktop controls."""

import re
import time
from pathlib import Path


APP = (0, 66, 1280, 797)
AUTH = (445, 210, 835, 791)
TOOLBAR = (0, 63, 1280, 155)
BOARD_TITLE = (80, 79, 193, 110)
PASSWORD = "DopameQA-202612!"
PRIMARY = "dopamecheck"
SECONDARY = "dopameother"
BOARD = "Offline Review"
THEME_SAMPLE = (900, 67, 990, 95)
SIGN_IN = r"^Sign In$|^登\s*[录陸]$"
LOGIN_NAME = r"Username or email|用\s*户\s*名\s*或\s*(?:电\s*子\s*)?邮\s*箱"
REGISTER_LINK = r"(Register|Create Account|注\s*册)$"
ADD_BOARD = r"Add (a )?Board|添\s*加\s*看\s*板|新\s*(?:增|建)\s*看\s*板"
SUBMIT = r"^(Add|Create|Save|添\s*加|新\s*增|创\s*建|保\s*存|确\s*定)$"
SIGN_UP = r"^(Create Account|创\s*建\s*账\s*户)$"


def text(value):
    return r"(?<!\w)" + re.escape(value) + r"(?!\w)"


def board_title(value):
    # Each fixture title starts with a different word. The original toolbar
    # uses a small typeface, so read the distinct beginning in its own area.
    return text(value.split(maxsplit=1)[0])


def field(screen, label, value, rect=AUTH):
    x, y = screen.wait_for(label, rect)
    screen.click(x, y)
    screen.fill(value)


def register(screen, account):
    screen.wait_for(LOGIN_NAME, AUTH, timeout=90)
    for _ in range(4):
        link = screen.find(REGISTER_LINK, AUTH)
        if link:
            screen.click(*link)
            break
        screen.scroll(745, 615, 3)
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
    _, y = screen.wait_for(SIGN_UP, (445, 210, 835, 510))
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
    if screen.find(SIGN_UP, (445, 210, 835, 510)):
        screen.scroll(745, 610, 4)
        screen.click_text(r"^(Register|Create Account|注\s*册|创\s*建\s*账\s*户)$",
                          (480, 550, 808, 735), timeout=15)
    screen.wait_for(ADD_BOARD, APP, timeout=120)
    screen.snapshot("wekan-registered-" + account)


def login(screen, account):
    _, y = screen.wait_for(SIGN_IN, (445, 210, 835, 510))
    screen.click(632, y + 114)
    screen.fill(account)
    screen.click(632, y + 191)
    screen.key("ctrl-a")
    screen.type_password(PASSWORD)
    screen.click_text(SIGN_IN, (480, 540, 805, 790))
    screen.wait_for(ADD_BOARD, APP, timeout=120)


def logout(screen, account):
    account_area = (1155, 66, 1280, 122)
    screen.wait_for(text(account), account_area, timeout=12)
    # The registered user's avatar is the actual menu button on this toolbar.
    screen.click(1175, 95)
    screen.wait_for(r"Member Settings|成\s*员\s*设\s*置|显\s*示.+依\s*赖\s*关\s*系", (48, 120, 445, 232), timeout=15)
    profile_menu = (49, 119, 585, 698)
    signout = r"(?:Log Out|Sign Out|退\s*出(?:\s*登\s*录)?|注\s*销)\s*$"
    for _ in range(7):
        command = screen.find(signout, profile_menu)
        if command:
            screen.click(*command)
            break
        screen.scroll(222, 595, 6)
        time.sleep(0.5)
    else:
        raise AssertionError("The member-settings menu did not reveal the sign-out action.")
    screen.wait_for(LOGIN_NAME, AUTH, timeout=120)


def go_to_boards(screen):
    # The leftmost toolbar control is the original board overview link.
    screen.click(30, 91)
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


def add_list(screen, name, previous=None):
    # The empty board shows a plus at the start of its default swimlane.
    # A populated board supplies a plus at the end of its last list header.
    action = screen.find(r"^Add (?:a )?List$|添\s*加\s*列\s*表", (840, 75, 1275, 117))
    if action is not None:
        candidates = [action]
    elif previous is None:
        candidates = [(28, 214), (29, 217), (32, 211), (25, 214)]
    else:
        x, y = screen.wait_for(text(previous), (0, 190, 1280, 260))
        nearby = screen.locate_wekan_add_list(x, y)
        candidates = [(nearby, y)] if nearby is not None else []
        candidates.extend((x + offset, y) for offset in (151, 170, 186, 205, 224, 241))
    save = r"^Save$|保\s*存"
    area = (0, 190, 1280, 430)
    for number, (x, y) in enumerate(candidates):
        if x >= 1280:
            continue
        screen.press(x, y)
        time.sleep(1)
        if number == 0:
            screen.snapshot("wekan-list-first-press-" + name.lower().replace(" ", "-"))
        field = screen.find(r"^Add (?:a )?List$|添\s*加\s*列\s*表", area)
        confirm = screen.find(save, area)
        if field is None and confirm is None:
            screen.key("Return")
            time.sleep(0.7)
            field = screen.find(r"^Add (?:a )?List$|添\s*加\s*列\s*表", area)
            confirm = screen.find(save, area)
            if field is None and confirm is None:
                continue
        screen.snapshot("wekan-list-composer-" + name.lower().replace(" ", "-"))
        if field is not None:
            screen.press(*field)
        screen.fill(name)
        candidate = screen.wait_for(text(name), area, 10)
        if confirm is None:
            confirm = screen.wait_for(save, area, 12)
        screen.press(*confirm)
        button_x, button_y = confirm
        button_area = (max(0, button_x - 48), button_y - 14, min(1280, button_x + 48), button_y + 14)
        time.sleep(0.7)
        if screen.find(save, button_area):
            # Some native engines give lane panning the initial mouse event.
            # From the text field, ordinary keyboard focus reaches Save.
            screen.press(*candidate)
            for _ in range(1 if previous is None else 2):
                screen.key("Tab")
            screen.key("space")
        if screen.find(save, button_area):
            raise AssertionError(f"The original form did not submit list {name}")
        screen.wait_for(text(name), (max(0, candidate[0] - 140), 190, 1280, 280), 45)
        screen.snapshot("wekan-list-created-" + name.lower().replace(" ", "-"))
        return
    raise AssertionError(f"The native swimlane add-list editor did not open for {name}")


def column_region(screen, column):
    x, y = screen.wait_for(rf"^{re.escape(column)}$", APP)
    return (max(0, x - 103), y + 6, min(1280, x + 115), 740)


def add_card(screen, column, title):
    rect = column_region(screen, column)
    screen.click_text(r"Add (a )?Card|添\s*加\s*卡\s*片|新\s*增\s*卡\s*片", rect)
    # WeKan's card composer focuses an unlabeled freeform textarea.
    time.sleep(0.5)
    screen.fill(title)
    screen.click_text(SUBMIT, rect)
    screen.wait_for(text(title), rect)
    screen.key("Escape")


def board_window(screen):
    before = screen.app_windows("WeKan")
    action = screen.find(r"^New Window$|^新\s*窗\s*口$", (848, 78, 1170, 112))
    screen.press(*(action or (985, 96)))
    screen.wait_for(board_title(BOARD), BOARD_TITLE, timeout=180)
    after = screen.app_windows("WeKan")
    if len(after) <= len(before):
        raise AssertionError("The shell did not report a second WeKan window.")
    screen.snapshot("wekan-second-native-window")


def next_window(screen):
    # The desktop task switcher's key chord changes the real native window.
    screen.key("alt-tab")
    time.sleep(2)
    screen.wait_for(board_title(BOARD), BOARD_TITLE, 45)


def check_details(screen, card, suffix, authoring):
    screen.click_text(text(card), APP)
    panel = (250, 105, 1280, 795)
    comment = "Comment " + suffix
    checklist = "Checklist " + suffix
    label = "Label " + suffix
    filename = f"proof-{suffix.lower()}.png"
    if authoring:
        screen.click_text(r"Add (a )?Label|添加标签|新增标签|^Labels$", panel)
        screen.click_text(r"Create Label|Add Label|创建标签|添加标签", panel)
        field(screen, r"^Name$|^名称$|标签名称", label, panel)
        screen.click_text(SUBMIT, panel)
        screen.click_text(text(label), panel)
        screen.key("Escape")
        screen.click_text(r"Set Due Date|Add Due Date|Due Date|到\s*期\s*日|截\s*[至止]\s*日\s*期", panel)
        screen.click_text(r"^16$", panel)
        screen.click_text(r"^Save$|^保存$|^确定$", panel)
        screen.click_text(r"Add Checklist|添\s*加\s*(?:检\s*查\s*)?清\s*单|新\s*增\s*(?:检\s*查\s*)?清\s*单", panel)
        field(screen, r"^Title$|Checklist (title|name)|检查清单(名称|标题)|^名称$", checklist, panel)
        screen.click_text(SUBMIT, panel)
        screen.click_text(r"Write a comment|Add Comment|撰写评论|添加评论", panel)
        screen.type(comment)
        screen.click_text(r"^(Send|Add|Comment|保存|发送|评论|添加)$", panel)
        screen.click_text(r"Add Attachment|Upload Attachment|添加附件|上传附件", panel)
        source = screen.find(r"Computer|本机|电脑|从设备", panel)
        if source:
            screen.click(*source)
        screen.choose_download(filename)
    screen.wait_for(text(label), panel, timeout=40)
    screen.wait_for(text(checklist), panel, timeout=40)
    screen.wait_for(text(comment), panel, timeout=40)
    screen.wait_for(text(filename), panel, timeout=60)
    screen.wait_for(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+16|16\s*日|16[/.-]\d", panel, timeout=20)
    screen.snapshot(f"wekan-{suffix.lower()}-details-" + ("created" if authoring else "reopened"))
    screen.click_text(text(filename), panel)
    screen.wait_for_cover(Path("candidate/scripts/fixtures/board-proof.png"), APP)
    screen.snapshot(f"wekan-{suffix.lower()}-attachment-" + ("created" if authoring else "reopened"))
    screen.key("Escape")
    screen.key("Escape")


def test_filter(screen, suffix):
    mark = "Label " + suffix
    review = "Review " + suffix
    control = "Control " + suffix
    screen.click(778, 96)
    screen.click_text(text(mark), APP)
    screen.wait_for(text(review), APP)
    if screen.find(text(control), APP):
        raise AssertionError("The unlabelled comparison card survived inclusive filtering.")
    screen.click_text(text(mark), APP)
    screen.wait_for(text(control), APP)
    if screen.find(text(review), APP):
        raise AssertionError("The labelled card survived an exclusion filter.")
    screen.click_text(text(mark), APP)
    screen.wait_for(text(review), APP)
    screen.wait_for(text(control), APP)
    screen.key("Escape")


def round_board(screen, suffix, previous=None):
    todo, done = f"Inbox {suffix}", f"Done {suffix}"
    review, control = f"Review {suffix}", f"Control {suffix}"
    add_list(screen, todo, previous)
    add_list(screen, done, todo)
    add_card(screen, done, control)
    board_window(screen)
    next_window(screen)
    add_card(screen, todo, review)
    next_window(screen)
    screen.wait_for(text(review), column_region(screen, todo), 45)
    screen.snapshot(f"wekan-{suffix.lower()}-second-window-new-card")
    next_window(screen)
    start = screen.wait_for(text(review), column_region(screen, todo))
    x, y = screen.wait_for(text(control), column_region(screen, done))
    screen.drag(start, (x, y + 32))
    next_window(screen)
    screen.wait_for(text(review), column_region(screen, done), 45)
    if screen.find(text(review), column_region(screen, todo)):
        raise AssertionError("The second window still shows the moved card in the source column.")
    screen.snapshot(f"wekan-{suffix.lower()}-second-window-moved-card")
    check_details(screen, review, suffix, authoring=True)
    test_filter(screen, suffix)


def reopen(screen, suffixes, expected_theme):
    screen.close_app("WeKan")
    screen.open_app("WeKan")
    screen.wait_for(text(BOARD) + "|" + LOGIN_NAME, APP, 240)
    if screen.find(LOGIN_NAME, AUTH):
        login(screen, PRIMARY)
    screen.wait_for(text(BOARD), APP, 240)
    enter_board(screen)
    if screen.dominant_color(THEME_SAMPLE) != expected_theme:
        raise AssertionError("The saved WeKan board colour changed after closing all windows.")
    for suffix in suffixes:
        screen.wait_for(text("Review " + suffix), column_region(screen, "Done " + suffix), 45)
        check_details(screen, "Review " + suffix, suffix, authoring=False)
    screen.snapshot(f"wekan-after-reopen-{len(suffixes)}")


def run(screen):
    register(screen, PRIMARY)
    create_board(screen, BOARD)
    round_board(screen, "First")
    # The board colour is a user setting, so it is selected by the original
    # board menu and verified again after both cold reopens.
    prior_theme = screen.dominant_color(THEME_SAMPLE)
    screen.click_text(r"Board Settings|Board Menu|看板设置", TOOLBAR)
    screen.click_text(r"Change Color|Change Colour|更改颜色|颜色", APP)
    screen.click_text(r"Orange|橙色", APP)
    expected_theme = screen.dominant_color(THEME_SAMPLE)
    if expected_theme == prior_theme:
        raise AssertionError("The WeKan board colour did not change when the menu action ran.")
    screen.snapshot("wekan-theme-before-close")
    reopen(screen, ["First"], expected_theme)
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
    create_board(screen, "Second Board")
    go_to_boards(screen)
    enter_board(screen)
    round_board(screen, "Second", "Done First")
    reopen(screen, ["First", "Second"], expected_theme)

"""Exercise the published acdev controls in the guest's active desktop session."""

import json
import re
import subprocess
import time

import glance
import puter
import wekan


def command(screen, label, *arguments):
    try:
        result = subprocess.run(
            ["acdev", *arguments, "--session", "vm"],
            text=True, capture_output=True, timeout=55,
        )
    except subprocess.TimeoutExpired as error:
        raise AssertionError(f"{label}: the desktop session did not respond in 55 seconds") from error
    (screen.evidence / f"{label}.txt").write_text(
        f"exit={result.returncode}\n{result.stdout}{result.stderr}", encoding="utf-8",
    )
    if result.returncode:
        raise AssertionError(f"{label}: {(result.stderr or result.stdout).strip()[-900:]}")
    return result.stdout


def semantic_control(screen, app):
    name = {
        "glance": r"返回面板|Back to dashboard",
        "puter": r"在新文件窗口打开|Open in a new Files window",
        "wekan": r"新窗口|New Window",
    }[app]
    tree = command(screen, f"{app}-semantic-tree", "inspect")
    for line in tree.splitlines():
        ref = re.search(r"\bw\d+\.\d+\b", line)
        if ref and re.search(name, line, re.IGNORECASE):
            command(screen, f"{app}-semantic-click", "act", ref.group(), "click")
            return
    raise AssertionError(f"The focused application did not expose a named control matching {name}")


def wekan_actions(screen, boards):
    _, suffix, _ = boards[-1]
    source, target, label = f"Inbox {suffix}", f"Done {suffix}", f"Label {suffix}"
    title = "Manager Proof"

    def action(name, values, label_suffix=""):
        result = command(screen, "wekan-action-" + name + label_suffix,
                         "action", "wekan", name, json.dumps(values))
        answer = json.loads(result)
        if answer.get("ok") is not True or answer.get("output") != values:
            raise AssertionError(f"The managed action {name} reported a failure: {result[:450]}")
        print(f"PASS WeKan application action {name}{label_suffix}", flush=True)

    def expect_card(stage, *, shown=True, with_label=False):
        name = wekan.text(title)
        if with_label:
            name += rf'[^"\n]*{wekan.text(label)}'
        pattern = rf'- link "[^"\n]*{name}[^"\n]*" \[w\d+\.\d+\]'
        deadline = time.monotonic() + 15
        while True:
            tree = command(screen, f"wekan-manager-card-{stage}-tree", "inspect")
            if bool(re.search(pattern, tree)) == shown:
                return
            if time.monotonic() >= deadline:
                raise AssertionError(f"The managed WeKan card has unexpected visibility at {stage}")
            time.sleep(1)

    action("create_card", {"list": source, "title": title})
    action("move_card", {"from_list": source, "to_list": target, "title": title})
    expect_card("moved")
    screen.snapshot("wekan-manager-card-created-and-moved")
    action("filter_by_label", {"label": label, "enabled": True})
    expect_card("filtered-unlabelled", shown=False)
    action("filter_by_label", {"label": label, "enabled": False}, "-clear")
    action("set_card_label", {"list": target, "title": title, "label": label, "enabled": True})
    action("filter_by_label", {"label": label, "enabled": True}, "-after-label")
    expect_card("filtered-labelled", with_label=True)
    screen.snapshot("wekan-manager-filtered-labeled-card")
    action("filter_by_label", {"label": label, "enabled": False}, "-clear-after-label")
    print("PASS WeKan application actions through the guest system agent: create, move, filter and label", flush=True)


def run_wekan_actions_on_fresh_guest(screen):
    board, suffix = wekan.BOARD, "First"
    wekan.register(screen, wekan.PRIMARY)
    wekan.create_board(screen, board)
    wekan.add_list(screen, f"Inbox {suffix}")
    wekan.add_list(screen, f"Done {suffix}")
    card = wekan.fixture_card("Review", suffix)
    wekan.add_card(screen, f"Done {suffix}", card)
    wekan.open_card_details(screen, card, suffix)
    wekan.add_card_label(screen, suffix)
    wekan.close_card_details(screen, card)
    wekan_actions(screen, [(board, suffix, None)])


def call_puter_action(screen, label, name, parameters, expected):
    result = command(screen, "puter-action-" + label, "action", "puter", name, json.dumps(parameters))
    answer = json.loads(result)
    if answer.get("ok") is not True or answer.get("output") != {"name": expected}:
        raise AssertionError(f"The managed Puter action {name} reported a failure: {result[:500]}")
    print(f"PASS Puter application action {name} ({label})", flush=True)


def puter_actions(screen, rounds):
    def action(name, parameters, expected):
        call_puter_action(screen, name, name, parameters, expected)

    puter.files(screen, "reviewerleaf")
    screen.click_text(puter.token("reviewerleaf"), puter.TOOLBAR)
    puter.open_folder(screen, "EVIDENCE-A")
    action("create_folder", {"name": "MANAGER-BOX"}, "MANAGER-BOX")
    screen.wait_for(puter.token("MANAGER-BOX"), puter.FILE_ROWS)

    screen.click_text(puter.NEW_WINDOW, puter.TOOLBAR)
    screen.wait_for(puter.token("EVIDENCE-A"), puter.EXPLORER_TITLE)
    screen.wait_for(puter.token("KEPT-A.txt"), puter.EXPLORER_FILES)
    action("rename_file", {"name": "KEPT-A.txt", "new_name": "REVIEW-A.txt"}, "REVIEW-A.txt")
    screen.wait_for(puter.token("REVIEW-A"), (479, 145, 590, 450))
    screen.wait_for(puter.token("REVIEW-A.txt"), puter.EXPLORER_FILES)
    puter.wait_absent(screen, puter.token("KEPT-A.txt"), puter.EXPLORER_FILES)
    screen.snapshot("puter-manager-rename-both-views")

    screen.press(1006, 190)
    puter.open_editor(screen, "REVIEW-A.txt")
    action("append_text", {"name": "REVIEW-A.txt", "text": "\nMANAGER SAVED"}, "REVIEW-A.txt")
    screen.wait_for(puter.SAVED, (264, 176, 510, 219), timeout=22)
    screen.wait_for("PERSISTED ALPHA", puter.APP)
    screen.wait_for("MANAGER SAVED", puter.APP)
    puter.back_to_files(screen, "REVIEW-A.txt")
    puter.check_saved(screen, "REVIEW-A.txt", "MANAGER SAVED")
    screen.snapshot("puter-manager-append-reopened")
    puter.check_trash(screen, ("TRASH-A.txt", "TRASH-B.txt")[:rounds], "after-manager-actions")
    print("PASS Puter managed actions updated both Files views and saved text that could be reopened", flush=True)


def verify(screen, app, state, *, required=False):
    failures = []
    if app == "wekan":
        try:
            wekan_actions(screen, state)
        except (AssertionError, ValueError) as error:
            print(f"WeKan application actions await verification: {error}", flush=True)
            failures.append(str(error))
    try:
        if app == "puter":
            puter.files(screen, "reviewerleaf")
        original_wekan_windows = screen.app_windows("WeKan") if app == "wekan" else set()
        semantic_control(screen, app)
        if app == "glance":
            glance.visible(screen, glance.HOME_MARK, glance.DASHBOARD, 25)
        elif app == "puter":
            screen.wait_for(puter.TRASH, puter.EXPLORER_TITLE, timeout=25)
            screen.wait_for(puter.token("TRASH-A.txt"), puter.EXPLORER_FILES, timeout=25)
        elif app == "wekan":
            deadline = time.monotonic() + 55
            while not (screen.app_windows("WeKan") - original_wekan_windows):
                if time.monotonic() >= deadline:
                    raise AssertionError("The named WeKan control did not create a second window")
                time.sleep(1)
        screen.snapshot(f"{app}-after-semantic-click")
        print(f"PASS {app}: selected an actual named element in the guest's semantic tree", flush=True)
    except AssertionError as error:
        print(f"{app} semantic controls await verification: {error}", flush=True)
        failures.append(str(error))
    if required and failures:
        raise AssertionError("; ".join(failures))

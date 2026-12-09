"""Run the acceptance steps against the unmodified native app window."""

import sys

import glance
import manager
import puter
import wekan
from screen import Screen


def storage_probe(screen):
    ready = r"PROBE\s+COMPLETE"
    screen.wait_for(ready, (244, 94, 1032, 687), 65)
    screen.snapshot("storage-first-open")
    screen.press(640, 150)
    screen.close_app("Probe")
    screen.open_app("Probe")
    screen.wait_for(ready, (244, 94, 1032, 687), 65)
    screen.snapshot("storage-reopen")


def native_window_probe(screen):
    screen.wait_for(r"PROBE\s+COMPLETE", (244, 94, 1032, 687), 65)
    button = screen.find(r"NATIVE WINDOW TEST", (263, 479, 570, 543))
    screen.press(*(button or (400, 504)))
    screen.wait_for(r"NATIVE\s+WINDOW\s+PROBE\s+FINISHED", timeout=90)
    screen.snapshot("native-window-probe")


def main():
    arguments = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    app = arguments[0]
    screen = Screen()
    if app == "probe":
        if len(arguments) > 1 and arguments[1].startswith("windows"):
            native_window_probe(screen)
        else:
            storage_probe(screen)
        return
    tests = {"glance": glance, "puter": puter, "wekan": wekan}
    puter_actions = app == "puter" and "--puter-actions" in sys.argv
    try:
        if "--wekan-actions-only" in sys.argv:
            manager.run_wekan_actions_on_fresh_guest(screen)
            return
        if len(arguments) > 1:
            rounds = int(arguments[1])
            if app == "wekan":
                reboot_state = wekan.run_on_fresh_guest(screen, rounds)
            else:
                arguments = {"rounds": rounds}
                if puter_actions:
                    arguments["on_signed_in"] = lambda: manager.call_puter_action(
                        screen, "startup-create", "create_folder", {"name": "AGENT-READY"}, "AGENT-READY"
                    )
                tests[app].run(screen, **arguments)
                reboot_state = rounds
        else:
            reboot_state = tests[app].run(screen)
        if "--reboot" in sys.argv:
            if app == "wekan":
                wekan.record_upload_connections(screen, "before-reboot")
            screen.reboot_guest()
            tests[app].verify_after_guest_reboot(screen, reboot_state)
            if puter_actions:
                manager.puter_actions(screen, reboot_state)
            manager.verify(screen, app, reboot_state, required=app == "wekan" and len(arguments) == 1)
    except Exception:
        screen.snapshot("functional-check-failed")
        try:
            if readback := getattr(tests[app], "verify_first_round_readback", None):
                readback(screen)
        except Exception as readback_error:
            print(f"Independent restart stopped: {readback_error}", flush=True)
        raise


if __name__ == "__main__":
    main()

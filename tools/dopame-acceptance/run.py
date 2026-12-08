"""Run the acceptance steps against the unmodified native app window."""

import sys

import glance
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
    app = sys.argv[1]
    screen = Screen()
    if app == "probe":
        if len(sys.argv) > 2 and sys.argv[2].startswith("windows"):
            native_window_probe(screen)
        else:
            storage_probe(screen)
        return
    tests = {"glance": glance, "puter": puter, "wekan": wekan}
    try:
        if len(sys.argv) > 2:
            rounds = int(sys.argv[2])
            if app == "wekan":
                wekan.run_on_fresh_guest(screen, rounds)
            else:
                tests[app].run(screen, rounds=rounds)
        else:
            tests[app].run(screen)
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

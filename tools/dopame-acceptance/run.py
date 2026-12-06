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


def main():
    app = sys.argv[1]
    screen = Screen()
    if app == "probe":
        storage_probe(screen)
        return
    tests = {"glance": glance, "puter": puter, "wekan": wekan}
    try:
        if app == "wekan" and len(sys.argv) > 2:
            wekan.run_on_fresh_guest(screen, int(sys.argv[2]))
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

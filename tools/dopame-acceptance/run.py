"""Run the acceptance steps against the unmodified native app window."""

import sys

import glance
import puter
import wekan
from screen import Screen


def main():
    tests = {"glance": glance, "puter": puter, "wekan": wekan}
    app = sys.argv[1]
    screen = Screen()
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

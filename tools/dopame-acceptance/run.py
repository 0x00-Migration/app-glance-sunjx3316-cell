"""Run the acceptance steps against the unmodified native app window."""

import sys

import puter
import wekan
from screen import Screen


def main():
    tests = {"puter": puter.run, "wekan": wekan.run}
    app = sys.argv[1]
    screen = Screen()
    try:
        tests[app](screen)
    except Exception:
        screen.snapshot("functional-check-failed")
        raise


if __name__ == "__main__":
    main()

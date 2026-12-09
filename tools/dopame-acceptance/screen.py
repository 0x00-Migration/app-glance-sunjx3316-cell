"""Operate the real Dopame desktop through QEMU's loopback display."""

import csv
import io
import os
import re
import shlex
import subprocess
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Word:
    text: str
    x: int
    y: int
    width: int
    height: int


def ocr_lines(tsv, offset=(0, 0), scale=1):
    groups = defaultdict(list)
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t"):
        if row["level"] != "5" or not row["text"].strip():
            continue
        group = tuple(row[field] for field in ("page_num", "block_num", "par_num", "line_num"))
        groups[group].append(Word(
            row["text"].strip(), int(row["left"]) // scale + offset[0], int(row["top"]) // scale + offset[1],
            int(row["width"]) // scale, int(row["height"]) // scale,
        ))
    return list(groups.values())


def match_position(lines, pattern):
    expression = re.compile(pattern, re.IGNORECASE)
    for words in lines:
        text = " ".join(word.text for word in words)
        match = expression.search(text)
        if not match:
            continue
        selected = []
        position = 0
        for word in words:
            end = position + len(word.text)
            if position < match.end() and end > match.start():
                selected.append(word)
            position = end + 1
        if selected:
            return (
                (min(word.x for word in selected) + max(word.x + word.width for word in selected)) // 2,
                (min(word.y for word in selected) + max(word.y + word.height for word in selected)) // 2,
            )
    return None


class Screen:
    def __init__(self, evidence=None):
        self.evidence = Path(evidence or os.environ["VM_EVIDENCE"])
        self.evidence.mkdir(parents=True, exist_ok=True)
        self.last_screen = self.evidence / "current.png"
        self.vncdo = Path(os.environ["RUNNER_TEMP"]) / "dopame-vnc" / "bin" / "vncdo"

    def _input(self, *arguments):
        subprocess.run(
            [str(self.vncdo), "-s", "127.0.0.1", *map(str, arguments)],
            stdout=subprocess.DEVNULL, check=True, timeout=45,
        )

    def click(self, x, y, button=1):
        self._input("move", x, y, "click", button)

    def press(self, x, y):
        self._input("move", x, y, "pause", 0.25, "mousedown", 1, "pause", 0.12, "mouseup", 1)

    def move(self, x, y):
        self._input("move", x, y)

    def right_click(self, x, y):
        self.click(x, y, button=3)

    def double_click(self, x, y):
        self._input("move", x, y, "click", 1, "pause", 0.13, "click", 1)

    def key(self, keysym):
        aliases = {"Return": "enter", "Escape": "esc", "Tab": "tab", "BackSpace": "bsp"}
        self._input("key", aliases.get(keysym, keysym))

    def type(self, text):
        if not text.isascii() or "\n" in text:
            raise ValueError("Use keyboard events for multiline text and ASCII test names.")
        self._input("type", text)

    def fill(self, text):
        self.key("ctrl-a")
        self.type(text)

    def type_password(self, password):
        punctuation = {"!": "shift-1", "-": "minus", ".": "."}
        actions = []
        for character in password:
            if character in punctuation:
                key = punctuation[character]
            elif character.isascii() and character.isupper():
                key = "shift-" + character.lower()
            elif character.isascii() and character.isalnum():
                key = character
            else:
                raise ValueError("The test password contains an unsupported keyboard symbol.")
            actions.extend(("key", key))
        self._input(*actions)

    def drag(self, start, end):
        # Keep the pointer held through an explicit series of positions.
        # The RFB client's compound drag stalls in this guest's sortable list.
        sx, sy = start
        tx, ty = end
        actions = ["move", sx, sy, "pause", 0.2, "mousedown", 1, "pause", 0.2]
        actions += ["move", sx, sy + 12, "pause", 0.1]
        for step in range(1, 13):
            x = sx + round((tx - sx) * step / 12)
            y = sy + 12 + round((ty - sy - 12) * step / 12)
            actions += ["move", x, y, "pause", 0.06]
        actions += ["pause", 0.3, "mouseup", 1, "pause", 0.2]
        self._input(*actions)

    def scroll(self, x, y, steps):
        button = 5 if steps > 0 else 4
        # Pauses keep the native guest from coalescing the RFB wheel events.
        self._input("move", x, y, *(["click", button, "pause", 0.028] * abs(steps)))

    def choose_download(self, filename, fixtures):
        dialog = r"(?:Open|Choose File|Select File|打\s*开|选\s*择\s*文\s*件)"
        self.wait_for(dialog, (460, 35, 800, 102), 25)
        library = self.find(r"Downloads|下\s*载", (103, 203, 218, 232))
        self.press(*(library or (145, 216)))
        try:
            self.wait_for(r"Downloads|下\s*载", (325, 85, 450, 122), 12)
        except AssertionError:
            # GTK's sidebar can move with recent locations. Its location field
            # accepts the same real guest file without depending on sidebar bounds.
            if not self.find(dialog, (460, 35, 800, 102)):
                raise
            self._input("key", "ctrl-l", "pause", 0.4, "type", "/home/tester/Downloads/" + filename,
                        "pause", 0.4, "key", "enter")
            # The location field can consume Enter without accepting the file.
            if self.find(dialog, (460, 35, 800, 102)):
                confirm = self.find(r"Open|打\s*开", (1174, 38, 1274, 79))
                self.press(*(confirm or (1220, 57)))
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if not self.find(dialog, (460, 35, 800, 102)):
                    return
                time.sleep(1)
            self.snapshot("file-chooser-location-unconfirmed")
            raise AssertionError("The chooser did not accept the fixture's guest path")
        entry = self.find(rf"(?<![\w-]){re.escape(filename)}(?![\w-])", (249, 150, 510, 271))
        if entry is None:
            # The GTK chooser sometimes selects its first row on arrival.
            # Its highlight obscures text to OCR. This fresh folder contains
            # only our fixtures in ascending name order.
            entry = (287, 165 + 26 * sorted(fixtures).index(filename))
        self.press(*entry)
        self.snapshot("file-chooser-" + Path(filename).stem.lower())
        # The GTK location field can retain focus after Enter in this image.
        # Activate the actual Open button after selecting the visible file.
        confirm = self.find(r"Open|打\s*开", (1174, 38, 1274, 79))
        self.press(*(confirm or (1220, 57)))
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if not self.find(dialog, (460, 35, 800, 102)):
                return
            time.sleep(1)
        raise AssertionError("The native file chooser did not return the selected Downloads file")

    def guest_command(self, command):
        return subprocess.check_output(
            ["acdev", "vm", "run", "--", command], text=True, timeout=75,
        )

    def _capture(self, filename):
        subprocess.run(
            ["acdev", "vm", "screenshot", str(filename)],
            stdout=subprocess.DEVNULL, check=True, timeout=25,
        )

    def _ocr(self, filename, rect=None, language="eng+chi_sim", page_mode="11", invert=False):
        from PIL import Image, ImageOps

        target = filename
        offset = (0, 0)
        scale = 1
        if rect is not None:
            target = self.evidence / "ocr-region.png"
            with Image.open(filename) as frame:
                region = frame.crop(rect)
                if invert:
                    region = ImageOps.invert(region.convert("L"))
                if invert or region.width <= 390 or region.height <= 100:
                    scale = 2
                    region = region.resize(
                        (region.width * scale, region.height * scale), Image.Resampling.BICUBIC,
                    )
                region.save(target)
            offset = rect[:2]
        # QEMU shares the runner's CPUs with Tesseract. Limit OCR to one worker
        # and let the caller try another frame if this one times out.
        try:
            words = subprocess.check_output(
                ["tesseract", str(target), "stdout", "--psm", page_mode, "-l", language, "tsv"],
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                stderr=subprocess.DEVNULL, text=True, timeout=25,
            )
        except subprocess.TimeoutExpired:
            print(f"OCR timed out for {target.name}; screenshot retained", flush=True)
            return []
        return ocr_lines(words, offset, scale)

    def find(self, pattern, rect=None, *, invert=False):
        self._capture(self.last_screen)
        position = match_position(self._ocr(self.last_screen, rect, invert=invert), pattern)
        if position is None and rect is not None:
            if pattern.isascii():
                position = match_position(self._ocr(self.last_screen, rect, language="eng", page_mode="6", invert=invert), pattern)
            if position is None:
                left, top, right, bottom = rect
                lines = ([word for word in row
                          if left <= word.x + word.width / 2 < right and top <= word.y + word.height / 2 < bottom]
                         for row in self._ocr(self.last_screen))
                position = match_position(lines, pattern)
        return position

    def wait_for(self, pattern, rect=None, timeout=30, *, invert=False):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            point = self.find(pattern, rect, invert=invert)
            if point is not None:
                return point
            time.sleep(1)
        self.snapshot("required-text-missing")
        raise AssertionError(f"No visible match for {pattern!r} in {rect} after {timeout}s")

    def click_text(self, pattern, rect=None, timeout=30):
        self.click(*self.wait_for(pattern, rect, timeout))

    def snapshot(self, label):
        if not re.fullmatch(r"[\w-]+", label):
            raise ValueError(f"Invalid screenshot label: {label!r}")
        picture = self.evidence / f"{label}.png"
        self._capture(picture)
        text = "\n".join(" ".join(word.text for word in row) for row in self._ocr(picture))
        (self.evidence / f"{label}.txt").write_text(text + "\n", encoding="utf-8")
        print(f"Captured {label}", flush=True)
        return picture

    def dominant_color(self, rect):
        from PIL import Image

        self._capture(self.last_screen)
        with Image.open(self.last_screen) as frame:
            colors = Counter(frame.convert("RGB").crop(rect).getdata())
        return colors.most_common(1)[0][0]

    def has_color(self, rect, color, minimum):
        from PIL import Image

        self._capture(self.last_screen)
        with Image.open(self.last_screen) as frame:
            return Counter(frame.convert("RGB").crop(rect).getdata())[color] >= minimum

    def has_keyboard_focus(self, rect, minimum=8):
        return self.has_color(rect, (0, 95, 204), minimum)

    def gray_plus(self, rect):
        from PIL import Image

        self._capture(self.last_screen)
        left, top, right, bottom = rect
        with Image.open(self.last_screen) as frame:
            pixels = frame.convert("RGB").load()
            for y in range(top + 4, bottom - 4):
                for x in range(left + 4, right - 4):
                    arms = ((x, y), (x - 4, y), (x + 4, y), (x, y - 4), (x, y + 4))
                    if all(pixels[point] == (166, 166, 166) for point in arms) and pixels[x - 4, y - 4][0] >= 230:
                        return x, y
        return None

    def filled_button(self, rect, fill, min_width=63):
        from PIL import Image

        self._capture(self.last_screen)
        left, top, right, bottom = rect
        with Image.open(self.last_screen) as frame:
            pixels = frame.convert("RGB").load()
            for y in range(top, bottom - 8):
                run_start = left
                for x in range(left, right):
                    if pixels[x, y] != fill:
                        run_start = x + 1
                        continue
                    if x - run_start < min_width:
                        continue
                    center = (x + run_start) // 2
                    if pixels[center, y + 7] == fill:
                        return center, y + 7
        return None

    def wait_for_cover(self, source, rect, timeout=45, *, optional=False):
        """The fixture contains three pale blue rectangles separated by dark blue."""
        from PIL import Image

        with Image.open(source) as fixture:
            image = fixture.convert("RGB")
            light, dark = image.getpixel((70, 76)), image.getpixel((103, 76))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self._capture(self.last_screen)
            with Image.open(self.last_screen) as frame:
                view = frame.convert("RGB").crop(rect)
                for y in range(0, view.height, 3):
                    row = [view.getpixel((x, y)) for x in range(view.width)]
                    runs = []
                    start = 0
                    for index in range(1, len(row) + 1):
                        if index == len(row) or row[index] != row[start]:
                            if index - start >= 5:
                                runs.append(row[start])
                            start = index
                    for i in range(len(runs) - 4):
                        if runs[i:i + 5] == [light, dark, light, dark, light]:
                            return True
            time.sleep(1)
        if optional:
            return False
        self.snapshot("attachment-cover-missing")
        raise AssertionError("The three-column PNG fixture never rendered in the actual window")

    def open_app(self, title):
        self._input("move", 1109, 15, "click", 1, "pause", 2, "type", title, "pause", 2, "key", "enter")

    def reboot_guest(self):
        boot_id = "cat /proc/sys/kernel/random/boot_id"
        before = self.guest_command(boot_id).strip()
        legacy_guest = bool(self.guest_command("command -v pacman || true").strip())
        if legacy_guest:
            self.guest_command('systemd-run --on-active=3s "$(command -v systemctl)" reboot')
        else:
            # The NixOS guest needs the host CLI to attach its device daemon
            # again after power cycling. Start the same writable overlay.
            subprocess.run(["acdev", "vm", "stop"], check=True, timeout=85)
            subprocess.run(
                ["acdev", "vm", "start", "--vnc", "--resolution", "1280x800", "--audio", "none", "--wait", "210"],
                check=True, timeout=235,
            )
        deadline = time.monotonic() + 200
        while time.monotonic() < deadline:
            time.sleep(5)
            try:
                after = subprocess.check_output(
                    ["acdev", "vm", "run", "--", boot_id], text=True,
                    stderr=subprocess.DEVNULL, timeout=12,
                ).strip()
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                continue
            if re.fullmatch(r"[a-f0-9-]{36}", after) and after != before:
                break
        else:
            raise AssertionError("The guest did not return with a different Linux boot ID")
        (self.evidence / "guest-boot-ids.txt").write_text(f"{before}\n{after}\n", encoding="utf-8")
        print(f"Confirmed guest reboot: {before} -> {after}", flush=True)
        time.sleep(10)
        if not legacy_guest:
            try:
                login = subprocess.run(
                    ["acdev", "vm", "login", "tester"], text=True, capture_output=True, timeout=40,
                )
                print(f"Guest greeter login command exited with {login.returncode}", flush=True)
            except subprocess.TimeoutExpired:
                print("The greeter login command timed out. Trying the visible greeter.", flush=True)
        for attempt in range(4):
            sessions = self.guest_command("loginctl list-sessions --no-legend")
            if re.search(r"\btester\s+seat0\b", sessions):
                break
            if attempt == 3:
                raise AssertionError("The tester graphical session did not return after reboot")
            self._input("key", "enter", "pause", 2, "move", 640, 418, "click", 1, "pause", 2,
                        "move", 93, 754, "click", 1, "pause", 2)
            if not self.find(r"\btester\b", (450, 370, 825, 452)):
                if not legacy_guest:
                    self.drag((640, 559), (640, 368))
                continue
            self._input("move", 610, 478, "click", 1, "type", os.environ["ACDEV_VM_PASSWORD"], "key", "enter")
            time.sleep(18)
        # A session can exist while the compositor is still drawing a black
        # frame or its splash screen. The desktop Dock verifies that the
        # launcher is ready before the next step tries to open an app.
        from PIL import Image

        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            self._capture(self.last_screen)
            with Image.open(self.last_screen) as frame:
                dock = frame.convert("RGB").crop((290, 720, 990, 795))
                if sum(max(pixel) - min(pixel) >= 70 for pixel in dock.getdata()) >= 500:
                    break
            time.sleep(2)
        else:
            raise AssertionError("The guest desktop Dock did not appear after login")
        self.snapshot("desktop-after-guest-reboot")

    def app_windows(self, title):
        source = self.guest_command(
            "journalctl -b --no-pager -o cat | grep -F " +
            shlex.quote('app Some("' + title.lower() + '")') + " || true"
        )
        opened = set()
        for kind, window in re.findall(r"window(open|close) window (\d+)", source):
            if kind == "open":
                opened.add(window)
            else:
                opened.discard(window)
        return opened

    def focused_app_window(self, title):
        source = self.guest_command(
            "journalctl -b --no-pager -o cat | grep -F 'desktop: focus window' | tail -30"
        )
        matches = re.findall(r'desktop: focus window (\d+) \(app Some\("([^"]+)"\).*? -> activate', source)
        if matches and matches[-1][1] == title.lower():
            return int(matches[-1][0])
        return None

    def close_app(self, title):
        """Click the actual title-bar close control, including overlapped windows."""
        from PIL import Image

        if not self.app_windows(title):
            raise AssertionError(f"The guest journal did not record the {title} window.")
        for _ in range(8):
            if not self.app_windows(title):
                return
            caption = rf"^{re.escape(title)}(?:\s+-\s+.+)?$"
            title_position = self.find(caption, (578, 35, 702, 88))
            if title_position is None:
                title_position = self.find(caption, (0, 34, 1280, 105))
            if title_position is None:
                self.snapshot("close-window-not-visible")
                raise AssertionError(f"The journal reports an open {title} window, but its title bar is not visible.")
            title_x, title_y = title_position
            with Image.open(self.last_screen) as frame:
                pixels = frame.convert("RGB").load()
                candidates = []
                for y in range(max(34, title_y - 11), min(105, title_y + 11)):
                    for x in range(max(0, 2 * title_x - 1280), title_x - 40):
                        r, g, b = pixels[x, y]
                        ry, gy, by = pixels[x + 20, y]
                        rg, gg, bg = pixels[x + 40, y]
                        if r > 200 and r - g > 65 and r - b > 65 and ry > 190 and gy > 130 and by < 150 and gg > rg + 35 and gg > bg + 35:
                            candidates.append((x, y))
                if not candidates:
                    self.snapshot("close-control-missing")
                    raise AssertionError(f"No close control in the {title} title bar")
                x, y = candidates[len(candidates) // 2]
            self.press(x, y)
            time.sleep(2)
        raise AssertionError(f"{title} still has visible windows after repeated closes")

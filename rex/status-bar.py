#!/usr/bin/env python3
"""Purple Frappé status panel for a dedicated Rex terminal."""
import base64
from functools import lru_cache
import json
import math
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
import unicodedata
import zlib

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
TMUX = shutil.which("tmux") or next(
    (path for path in ("/opt/homebrew/bin/tmux", "/usr/local/bin/tmux") if os.access(path, os.X_OK)),
    "tmux",
)
BG = "41;36;55"
FG = "229;221;240"
MUTED = "173;157;190"
ACTIVE = "206;192;240"
CHIP = "64;54;79"
COVER_PIXELS = 50
SPOTIFY_LOGO_PIXELS = 18
CONTEXT_INTERVAL = 0.2
TMUX_CONTEXT = (
    "#{client_tty}\t#{session_name}\t#{pane_current_path}\t"
    "#{W:#{window_index}\t#{window_active}\t#{window_name}\x1e}"
)

# Outlines on a 24 × 24 grid, rasterised at the actual terminal cell size.
ICONS = {
    "spotify": ("166;209;137", 8, (
        ((7, 10), (10, 9), (14, 9), (18, 11)),
        ((8, 13), (11, 12), (14, 12), (17, 14)),
        ((9, 16), (12, 15), (15, 16)),
    )),
    "folder": ("229;200;144", 0, (
        ((4, 18), (4, 7), (5, 6), (10, 6), (12, 8), (19, 8), (20, 9), (20, 17),
         (19, 18), (4, 18)), ((4, 11), (20, 11)),
    )),
    "session": ("206;192;240", 0, (
        ((6, 6), (18, 6), (20, 8), (20, 16), (18, 18), (6, 18), (4, 16), (4, 8), (6, 6)),
        ((7, 9), (10, 12), (7, 15)), ((12, 15), (16, 15)),
    )),
    "ping": ("140;170;238", 0, (
        ((4, 9), (8, 7), (12, 6), (16, 7), (20, 9)),
        ((7, 12), (10, 10.5), (14, 10.5), (17, 12)), ((10, 15), (12, 14), (14, 15)),
        ((12, 18), (12, 18.2)),
    )),
    "load": ("244;184;228", 0, (
        ((3, 12), (7, 12), (9.5, 6), (13.5, 18), (16, 12), (21, 12)),
    )),
    "cpu": ("239;159;118", 0, (
        ((7, 7), (17, 7), (17, 17), (7, 17), (7, 7)), ((10, 10), (14, 10), (14, 14), (10, 14), (10, 10)),
        ((9, 4), (9, 7)), ((15, 4), (15, 7)), ((9, 17), (9, 20)), ((15, 17), (15, 20)),
        ((4, 9), (7, 9)), ((4, 15), (7, 15)), ((17, 9), (20, 9)), ((17, 15), (20, 15)),
    )),
    "battery": ("166;209;137", 0, (
        ((5, 7), (17, 7), (18, 8), (18, 16), (17, 17), (5, 17), (4, 16), (4, 8), (5, 7)),
        ((21, 10), (21, 14)), ((7.5, 12), (14.5, 12)),
    )),
    "clock": ("206;192;240", 8, (((12, 7), (12, 12), (15, 14)),)),
}
# A music note drawn on the default cover when no song is playing.
DEFAULT_COVER_NOTE = (MUTED, 0, (
    ((14, 16), (14, 6), (18, 7.5)),
    ((11, 14.5), (13, 14.5), (14, 15.5), (14, 16.5), (13, 17.5), (11, 17.5), (10, 16.5),
     (10, 15.5), (11, 14.5)),
))


def command(*args, timeout=3):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace",
                              timeout=timeout, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def cell_width(char):
    if unicodedata.category(char) in {"Mn", "Me", "Cf"}:
        return 0
    return 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1


def width(value):
    return sum(map(cell_width, value))


def clipped(value, limit):
    value = " ".join(value.split())
    value = "".join(char for char in value if unicodedata.category(char) != "Cc")
    if limit <= 0:
        return ""
    if width(value) <= limit:
        return value
    result = []
    remaining = limit - 1
    for char in value:
        remaining -= cell_width(char)
        if remaining < 0:
            break
        result.append(char)
    return "".join(result) + "…"


def move(row, col):
    return f"\033[{row};{col}H"


def graphics_packets(data, fields, chunk_size=4096):
    chunks = base64.b64encode(data).decode("ascii")
    parts = [chunks[index:index + chunk_size] for index in range(0, len(chunks), chunk_size)]
    packets = [f"\033_G{fields},m={int(len(parts) > 1)};{parts[0]}\033\\"]
    for index, part in enumerate(parts[1:], 2):
        packets.append(f"\033_Gm={int(index < len(parts))};{part}\033\\")
    return packets


def picture(data, row, col, columns, rows, encoding):
    placement = f"c={columns},r={rows}," if columns and rows else ""
    fields = f"a=T,q=2,C=1,{placement}{encoding}"
    return move(row, col) + "".join(graphics_packets(data, fields))


def near_segment(x, y, segment):
    ax, ay, dx, dy, length_squared = segment
    x, y = x - ax, y - ay
    along = max(0, min(1, (x * dx + y * dy) / length_squared))
    return (x - along * dx) ** 2 + (y - along * dy) ** 2 <= 0.9 ** 2


@lru_cache(maxsize=32)
def icon_pixels(name, wide, high):
    return outline_pixels(*ICONS[name], wide, high)


def outline_pixels(colour, ring, paths, wide, high):
    rgb = bytes(map(int, colour.split(";")))
    lines = []
    for path in paths:
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            dx, dy = bx - ax, by - ay
            lines.append((ax, ay, dx, dy, dx * dx + dy * dy))

    scale = min(wide, high) / 24
    samples = (0.125, 0.375, 0.625, 0.875)
    xs = [[12 + (x + sample - wide / 2) / scale for sample in samples] for x in range(wide)]
    ys = [[12 + (y + sample - high / 2) / scale for sample in samples] for y in range(high)]
    pixels = bytearray()
    for sample_y in ys:
        for sample_x in xs:
            coverage = 0
            for x in sample_x:
                for y in sample_y:
                    inside_ring = ring and (ring - 0.9) ** 2 <= (x - 12) ** 2 + (y - 12) ** 2 <= (ring + 0.9) ** 2
                    if inside_ring or any(near_segment(x, y, line) for line in lines):
                        coverage += 1
            pixels.extend(rgb + bytes([round(coverage * 255 / 16)]))
    return bytes(pixels)


def icon(name, row, col, cells):
    wide, high = cells[0] * 2, cells[1]
    return picture(icon_pixels(name, wide, high), row, col, 2, 1, f"f=32,s={wide},v={high}")


def png(rgba, wide, high):
    rows = b"".join(b"\0" + rgba[y * wide * 4:(y + 1) * wide * 4] for y in range(high))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", wide, high, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


@lru_cache(maxsize=1)
def default_cover():
    note = outline_pixels(*DEFAULT_COVER_NOTE, COVER_PIXELS, COVER_PIXELS)
    background = bytes(map(int, CHIP.split(";")))
    pixels = bytearray()
    for index in range(0, len(note), 4):
        alpha = note[index + 3]
        pixels.extend(round(fg * alpha / 255 + bg * (255 - alpha) / 255)
                      for fg, bg in zip(note[index:index + 3], background))
        pixels.append(255)
    return png(bytes(pixels), COVER_PIXELS, COVER_PIXELS)


def badge(name, value, row, col, cells):
    colour = ICONS[name][0]
    return icon(name, row, col, cells) + move(row, col + 2) + f"\033[38;2;{colour}m " + value


def track_info():
    try:
        return json.loads(command("/bin/bash", SCRIPTS / "tmux-nowplaying.sh", "--json") or "{}")
    except ValueError:
        return {}


def fetch_cover(url, cache):
    if not url.startswith("https://"):
        return b""
    source, png = cache / "cover", cache / "cover.png"
    try:
        subprocess.run(
            ["/usr/bin/curl", "-fsS", "--proto", "=https", "--max-time", "4",
             "--max-filesize", "4194304", "-o", source, "--", url],
            check=True, capture_output=True, timeout=5,
        )
        subprocess.run(
            ["/usr/bin/sips", "-z", str(COVER_PIXELS), str(COVER_PIXELS),
             "-s", "format", "png", source, "--out", png],
            check=True, capture_output=True, timeout=3,
        )
        return png.read_bytes()
    except (OSError, subprocess.SubprocessError):
        return b""


def spotify_logo(cache):
    for applications in (Path("/Applications"), Path.home() / "Applications"):
        icon_path = applications / "Spotify.app/Contents/Resources/AppIcon.icns"
        if not icon_path.is_file():
            continue
        target = cache / "spotify.png"
        command("/usr/bin/sips", "-s", "format", "png", "-z", str(SPOTIFY_LOGO_PIXELS),
                str(SPOTIFY_LOGO_PIXELS), icon_path, "--out", target)
        if target.is_file():
            return target.read_bytes()
    return b""


def context(tty, directory, session):
    windows = []
    if tty:
        data = command(TMUX, "display-message", "-p", "-c", tty, TMUX_CONTEXT, timeout=0.2)
        fields = data.split("\t", 3)
        if len(fields) == 4 and fields[0] == tty:
            _, session, directory, records = fields
            for record in records.split("\x1e"):
                window = record.split("\t", 2)
                if len(window) == 3:
                    index, active, name = window
                    windows.append((f"{index} {name}", active == "1"))
    return Path(directory).name or "/", session, windows


def system_metrics():
    load = " ".join(f"{value:.2f}" for value in os.getloadavg()[:2])
    sample = command("/usr/bin/top", "-l", "2", "-n", "0", "-s", "1")
    idle = re.findall(r"([\d.]+)% idle", sample)
    battery = re.search(r"(\d+%)", command("/usr/bin/pmset", "-g", "batt"))
    return [
        ("clock", time.strftime("%H:%M")),
        ("battery", battery[1] if battery else "—"),
        ("cpu", f"{100 - float(idle[-1]):.0f}%" if idle else "—"),
        ("load", load),
        ("ping", command("/bin/bash", SCRIPTS / "tmux-ping.sh") or "—"),
    ]


def fitted_windows(windows, budget):
    if budget < 5:
        return []
    windows = [(clipped(label, min(18, budget - 3)), active) for label, active in windows]
    total = sum(width(label) + 3 for label, _ in windows)
    if total > budget:
        windows = [(label, active) for label, active in windows if active]
    return windows


def window_badges(windows, budget):
    output = []
    columns = 0
    for label, active in fitted_windows(windows, budget):
        background, foreground = (ACTIVE, BG) if active else (CHIP, MUTED)
        output.append(f"\033[48;2;{background};38;2;{foreground}m {label} \033[48;2;{BG}m ")
        columns += width(label) + 3
    return "".join(output), columns


def frame(size, cells, track, cover, logo, folder, session, windows, metrics):
    columns, rows = size
    output = ["\033_Ga=d,d=A,q=2\033\\\033[0m\033[2J\033[H"]
    if columns < 10:
        return "".join(output) + "\033[0m"

    tabs, tab_columns = window_badges(windows, columns // 4)
    cell_width_px, cell_height_px = cells
    body_rows = min(rows, math.ceil(COVER_PIXELS / cell_height_px))
    first_row = rows - body_rows + 1
    for stripe_row in range(first_row, rows + 1):
        output.append(move(stripe_row, 1) + f"\033[48;2;{BG}m\033[2K")
    row = first_row + body_rows // 2
    output.append(move(row, 1) + tabs)
    music_start = tab_columns + 1
    cover_columns = math.ceil(COVER_PIXELS / cell_width_px)
    if cover and rows * cell_height_px >= COVER_PIXELS and columns >= cover_columns + music_start + 8:
        # With no cell dimensions, Kitty places the PNG at its native pixel size.
        cover_offset = body_rows * cell_height_px - COVER_PIXELS
        output.append(picture(cover, first_row, music_start, None, None, f"f=100,Y={cover_offset}"))
        music_start += cover_columns + 1

    title = track.get("title") or "Spotify idle"
    artist = track.get("artist")
    music = f"{artist} · {title}" if artist else title

    logo_columns = math.ceil(SPOTIFY_LOGO_PIXELS / cell_width_px)
    if logo and (rows - row + 1) * cell_height_px >= SPOTIFY_LOGO_PIXELS and music_start + logo_columns < columns:
        output.append(picture(logo, row, music_start, None, None, "f=100"))
        music_text = music_start + logo_columns + 1
    else:
        output.append(icon("spotify", row, music_start, cells))
        music_text = music_start + 3

    # Give the song room first, then add the metrics that fit. On wide
    # terminals the used fields form a single right-aligned group.
    right = []
    available = columns - music_text - min(24, columns // 3) - 1
    for name, value in [*metrics, ("folder", folder), ("session", session)]:
        value = clipped(value, 18)
        space = width(value) + 4
        if space <= available:
            right.append((name, value, space))
            available -= space

    right_start = columns - sum(space for _, _, space in right)
    output.append(move(row, music_text) + f"\033[38;2;{FG}m"
                  + clipped(music, right_start - music_text - 1))

    col = right_start
    for name, value, space in reversed(right):
        output.append(badge(name, value, row, col, cells))
        col += space

    return "".join(output) + "\033[0m"


def compact_pane(session_id, anchor_id):
    block_id = os.environ.get("REX_BLOCK")
    fallback = (8, 18)
    if not block_id:
        return fallback
    rex = shutil.which("rex") or (
        "/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"
    )
    # Apply the compact divider after the client has balanced the new split.
    command(rex, "--autostart=false", "api", "call", "--session", session_id, "session.resize_pane",
            json.dumps({"before_block_id": anchor_id, "after_block_id": block_id,
                        "direction": "vertical", "ratio": 0.99}))
    response = command(rex, "--autostart=false", "api", "call", "--session", session_id,
                       "com.superlogical.terminal.size", json.dumps({"block_id": block_id, "args": {}}))
    size = json.loads(response or "{}")
    return size.get("cell_width_px") or fallback[0], size.get("cell_height_px") or fallback[1]


def sample_background(cache, updates, stop):
    url = None
    cover = b""
    logo = spotify_logo(cache)
    next_cover_attempt = 0
    while not stop.is_set():
        track = track_info()
        new_url = track.get("artwork") or ""
        if new_url != url or (new_url and not cover and time.monotonic() >= next_cover_attempt):
            cover = fetch_cover(new_url, cache)
            url = new_url
            next_cover_attempt = time.monotonic() + 30
        # Hide a paused song and its cover; keep the cover for when it resumes.
        if track.get("playing"):
            shown, artwork = track, cover or default_cover()
        else:
            shown = {"title": "Spotify paused"} if track.get("title") else {}
            artwork = default_cover()
        updates.put((shown, artwork, logo, system_metrics()))
        stop.wait(4)


def main():
    if not sys.stdout.isatty():
        sys.exit("Open the status bar in a dedicated Rex terminal pane.")

    tty, directory, session, session_id, anchor_id = sys.argv[1:]
    previous = None
    track, cover, logo, metrics = {}, b"", b"", []
    cells = (8, 18)
    compact_at = time.monotonic() + 0.6
    updates = SimpleQueue()
    stop = Event()
    print("\033[?1049h\033[?25l", end="", flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix="rex-status-") as cache:
            worker = Thread(target=sample_background, args=(Path(cache), updates, stop), daemon=True)
            worker.start()
            try:
                while True:
                    if compact_at and time.monotonic() >= compact_at:
                        cells = compact_pane(session_id, anchor_id)
                        compact_at = None
                    try:
                        track, cover, logo, metrics = updates.get_nowait()
                    except Empty:
                        pass
                    folder, label, windows = context(tty, directory, session)
                    state = (os.get_terminal_size(), cells, track, cover, logo, folder, label, windows, metrics)
                    if state != previous:
                        print("\033[?2026h" + frame(*state) + "\033[?2026l", end="", flush=True)
                        previous = state
                    time.sleep(CONTEXT_INTERVAL)
            finally:
                stop.set()
                worker.join()
    except KeyboardInterrupt:
        pass
    finally:
        print("\033_Ga=d,d=A,q=2\033\\\033[0m\033[?25h\033[?1049l", end="", flush=True)


if __name__ == "__main__":
    def stop(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    main()

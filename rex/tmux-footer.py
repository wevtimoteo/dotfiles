#!/usr/bin/env python3
"""Host the Rex image bar in a three-row tmux footer."""
import math
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
from runpy import run_path
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time

bar = run_path(str(Path(__file__).resolve().with_name("status-bar.py")))
OWNER = "@rex_image_footer"
STOP = "@rex_image_footer_stop"
OPTIONS = ("status-position", "status-format[0]", "status-format[1]", "status-format[2]", "status")
PLACEHOLDER = "\U0010eeee"
ROW_MARKS = ("\u0305", "\u030d", "\u030e")
# About 5 seconds of polls without the client before the footer stops.
MISSING_POLLS = 25
CLIENT_FORMAT = (
    "#{client_tty}\t#{session_id}\t#{session_attached}\t#{client_width}\t#{pane_tty}\t"
    "#{session_name}\t#{pane_current_path}\t#{@rex_image_footer_stop}\t"
    "#{W:#{window_index}\t#{window_active}\t#{window_name}\x1e}"
)


def tmux(*args, timeout=1):
    return subprocess.run((bar["TMUX"], *args), capture_output=True, text=True,
                          errors="replace", timeout=timeout, check=True).stdout.rstrip("\n")


def batch(commands):
    args = []
    for command in commands:
        if args:
            args.append(";")
        args.extend(command)
    tmux(*args)


def client(tty):
    result = tmux("display-message", "-p", "-c", tty, CLIENT_FORMAT, timeout=0.2)
    fields = result.split("\t", 8)
    if len(fields) != 9 or fields[0] != tty or fields[2] != "1" or not fields[3].isdigit():
        return None
    _, session_id, _, columns, pane_tty, session, directory, stop_pid, records = fields
    windows = []
    for record in records.split("\x1e"):
        parts = record.split("\t", 2)
        if len(parts) == 3:
            index, active, name = parts
            windows.append((f"{index} {name}", active == "1"))
    return session_id, int(columns), pane_tty, session, Path(directory).name or "/", windows, stop_pid


def restore_options(session_id, owner):
    if tmux("show-options", "-qv", "-t", session_id, OWNER) != owner:
        return False
    previous = json.loads(owner)["previous"]
    restore = [
        ("set-option", "-t", session_id, name, previous[name]) if name in previous
        else ("set-option", "-ut", session_id, name) for name in OPTIONS
    ]
    restore.extend(("set-option", "-ut", session_id, name) for name in (STOP, OWNER))
    batch(restore)
    return True


def toggle_state(tty):
    attached = client(tty)
    if not attached:
        return "unavailable"
    session_id = attached[0]
    owner = tmux("show-options", "-qv", "-t", session_id, OWNER)
    if not owner:
        return "start"

    if footer_running(owner, tty):
        tmux("set-option", "-t", session_id, STOP, str(json.loads(owner)["pid"]))
        return "stopping"
    restore_options(session_id, owner)
    return "start"


def rgb(colour):
    return "#" + "".join(f"{int(part):02x}" for part in colour.split(";"))


def literal(value, limit):
    return bar["clipped"](value, limit).replace("#", "##")


def placeholders(image_id, row, columns):
    # The remaining cells inherit the row and increment the column.
    return f"#[fg=#{image_id:06x}]" + PLACEHOLDER + ROW_MARKS[row] + ROW_MARKS[0] + PLACEHOLDER * (columns - 1)


def send_graphics(pane_tty, packets):
    path = Path(pane_tty)
    if path.parent != Path("/dev") or not path.name.startswith(("ttys", "tty")):
        raise ValueError("tmux did not supply a terminal device")
    with path.open("wb") as tty:
        if not stat.S_ISCHR(os.fstat(tty.fileno()).st_mode):
            raise ValueError("tmux pane is not a character device")
        for packet in packets:
            tty.write(("\033Ptmux;" + packet.replace("\033", "\033\033") + "\033\\").encode())


def image_placement(name, data, cell_size, cache):
    cell_width, cell_height = cell_size
    if name in ("cover", "logo"):
        pixels = bar["COVER_PIXELS"] if name == "cover" else bar["SPOTIFY_LOGO_PIXELS"]
        rows = 3 if name == "cover" else 1
        # At very small fonts a 50 px cover must scale down to fit the footer.
        columns = math.ceil(pixels / cell_width)
        if cell_height * rows >= pixels:
            source = cache / "footer-source.png"
            padded = cache / "footer-padded.png"
            source.write_bytes(data)
            subprocess.run(("/usr/bin/sips", "--padToHeightWidth", str(cell_height * rows),
                            str(cell_width * columns), "--padColor", rgb(bar["BG"])[1:],
                            source, "--out", padded), capture_output=True, check=True, timeout=2)
            data = padded.read_bytes()
        return data, rows, columns, "f=100"
    return bar["icon_pixels"](name, cell_width * 2, cell_height), 1, 2, f"f=32,s={cell_width * 2},v={cell_height}"


def footer_lines(columns, session, directory, windows, track, metrics, images):
    if columns < 10:
        return ("", "", "")
    prefix = f"#[align=left,fill={rgb(bar['BG'])},bg={rgb(bar['BG'])}]"
    tabs = []
    used = 0
    for label, active in bar["fitted_windows"](windows, columns // 4):
        background, foreground = ("ACTIVE", "BG") if active else ("CHIP", "MUTED")
        tabs.append(f"#[bg={rgb(bar[background])},fg={rgb(bar[foreground])}] {literal(label, 18)} "
                    f"#[bg={rgb(bar['BG'])}] ")
        used += bar["width"](label) + 3

    lines = [prefix + " " * used, prefix + "".join(tabs), prefix + " " * used]
    if "cover" in images and used + images["cover"][1] + 10 < columns:
        image_id, span = images["cover"]
        for row in range(3):
            lines[row] += placeholders(image_id, row, span) + " "
        used += span + 1

    logo = images.get("logo") or images.get("spotify")
    if logo and used + logo[1] + 3 < columns:
        image_id, span = logo
        lines[1] += placeholders(image_id, 0, span) + " "
        used += span + 1

    right = []
    available = columns - used - min(24, columns // 3) - 1
    for name, value in [*metrics, ("folder", directory), ("session", session)]:
        value = bar["clipped"](value, 18)
        icon = images.get(name)
        span = icon[1] if icon else 0
        space = bar["width"](value) + span + 2
        if space <= available:
            symbol = placeholders(icon[0], 0, span) if icon else ""
            right.append((symbol + f"#[fg={rgb(bar['ICONS'][name][0])}] {literal(value, 18)} ", space))
            available -= space

    title = track.get("title") or "Spotify idle"
    artist = track.get("artist")
    music = f"{artist} · {title}" if artist else title
    if artist and not track.get("playing"):
        music = f"Paused · {music}"
    lines[1] += f"#[fg={rgb(bar['FG'])}]" + literal(music, columns - used - sum(n for _, n in right) - 1)
    lines[1] += "#[align=right]" + "".join(segment for segment, _ in reversed(right))
    return tuple(lines)


def footer_running(owner, tty):
    pid = str(json.loads(owner)["pid"])
    process = bar["command"]("/bin/ps", "-ww", "-p", pid, "-o", "command=")
    return "tmux-footer.py" in process and tty in process


def claim(session_id, tty):
    stale = tmux("show-options", "-qv", "-t", session_id, OWNER)
    if stale:
        if footer_running(stale, tty) and json.loads(stale)["pid"] != os.getpid():
            raise ValueError("another image footer owns this session")
        restore_options(session_id, stale)
    previous = {}
    for name in OPTIONS:
        if tmux("show-options", "-q", "-t", session_id, name):
            previous[name] = tmux("show-options", "-qv", "-t", session_id, name)
    owner = json.dumps({"pid": os.getpid(), "previous": previous})
    # -o fails when another footer already owns the session.
    tmux("set-option", "-o", "-t", session_id, OWNER, owner)
    return owner


def run_footer(tty, cells):
    attached = client(tty)
    if not attached:
        sys.exit("The image footer needs one attached client in the tmux session.")
    session_id = attached[0]
    pid = str(os.getpid())
    owner = claim(session_id, tty)
    images = {}
    uploaded = {}
    ids = {name: secrets.randbelow(0xf00000) + 0x100000 for name in (*bar["ICONS"], "cover", "logo")}
    track, cover, logo, metrics = {}, b"", b"", []
    updates = SimpleQueue()
    stop = Event()
    last_lines = None
    missing = 0
    refresh_images_at = 0
    last_error = None

    try:
        with tempfile.TemporaryDirectory(prefix="rex-footer-") as directory:
            cache = Path(directory)
            worker = Thread(target=bar["sample_background"], args=(cache, updates, stop), daemon=True)
            worker.start()
            try:
                while True:
                    try:
                        attached = client(tty)
                    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                        attached = None
                    if not attached:
                        # Allow for slow polls and session switches before giving up.
                        missing += 1
                        if missing >= MISSING_POLLS:
                            break
                    elif attached[-1] == pid:
                        break
                    else:
                        missing = 0
                        if attached[0] != session_id:
                            # Follow the client to its new session.
                            restore_options(session_id, owner)
                            owner = claim(attached[0], tty)
                            session_id = attached[0]
                            uploaded, last_lines, refresh_images_at = {}, None, 0
                        _, columns, pane_tty, session, folder, windows, _ = attached
                        try:
                            new_sample = False
                            try:
                                track, cover, logo, metrics = updates.get_nowait()
                                new_sample = True
                            except Empty:
                                pass
                            now = time.monotonic()
                            if new_sample or (uploaded and now >= refresh_images_at) or (images and not uploaded):
                                resending = now >= refresh_images_at
                                assets = {name: b"" for name in bar["ICONS"]}
                                if cover:
                                    assets["cover"] = cover
                                if logo:
                                    assets["logo"] = logo
                                packets = []
                                images = {}
                                for name, data in assets.items():
                                    image_id = ids[name]
                                    old = uploaded.get(name)
                                    if resending or not old or old[0] != data:
                                        payload, rows, cols, encoding = image_placement(name, data, cells, cache)
                                        packets.append(f"\033_Ga=d,d=I,q=2,i={image_id}\033\\")
                                        fields = f"a=T,U=1,q=2,i={image_id},c={cols},r={rows},{encoding}"
                                        packets.extend(bar["graphics_packets"](payload, fields, chunk_size=2048))
                                        uploaded[name] = data, cols
                                    else:
                                        cols = old[1]
                                    images[name] = image_id, cols
                                if packets:
                                    send_graphics(pane_tty, packets)
                                if resending:
                                    refresh_images_at = now + 12
                            lines = footer_lines(columns, session, folder, windows, track, metrics, images)
                            if lines != last_lines:
                                commands = [("set-option", "-t", session_id, f"status-format[{i}]", line)
                                            for i, line in enumerate(lines)]
                                if last_lines is None:
                                    commands.extend((("set-option", "-t", session_id, "status-position", "bottom"),
                                                     ("set-option", "-t", session_id, "status", "3")))
                                batch(commands)
                                last_lines = lines
                        except (OSError, ValueError, subprocess.SubprocessError) as error:
                            # Keep the footer alive and retry on the next poll.
                            if str(error) != last_error:
                                print(f"Image footer update failed: {error}", file=sys.stderr, flush=True)
                                last_error = str(error)
                    stop.wait(bar["CONTEXT_INTERVAL"])
            finally:
                stop.set()
                worker.join()
    finally:
        try:
            if restore_options(session_id, owner):
                attached = client(tty)
                if attached and attached[0] == session_id:
                    send_graphics(attached[2], [f"\033_Ga=d,d=I,q=2,i={ids[name]}\033\\" for name in uploaded])
        except (OSError, subprocess.SubprocessError):
            pass


def stop(_signal, _frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        if sys.argv[1] == "--toggle-state":
            print(toggle_state(sys.argv[2]))
        else:
            run_footer(sys.argv[1], tuple(map(int, sys.argv[2:4])))
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Image footer stopped: {error}")

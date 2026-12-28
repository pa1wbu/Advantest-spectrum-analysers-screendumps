#!/usr/bin/env python3
"""advantest_plt.py - copy an Advantest analyzer's own screen plot (HP-GL) over GPIB.

  python advantest_plt.py 27             analyzer at GPIB address 27
  python advantest_plt.py PLT_27.plt     redraw a saved plot, no GPIB needed

Companion to advantest_screen_dump.py. That one makes the nicer picture with more
information; this one shows what the analyzer itself would send to a pen plotter.
Every run writes a .plt file (the raw HP-GL) and a .png, and prints which pen drew what.

It uses the PLT command, which is not in the manual. The PC stays the bus controller, so
the plotter clash of PLOT EXECUTE with a controller-only adapter does not occur. It only
copies the screen: no setting or measurement is changed. The analyzer does not sweep while
it sends (3 to 6 s). Softkey names are not in the plot.

Tested on an R3261 with firmware E02 and E20 and a Keysight 82357B: one trace with both,
two traces with E20. EasyATE uses PLT on an R3361A with firmware F00. U3641: one trace OK;
it sends no EOI at the end of the plot, so the script asks TYPE? first and on a U-model
stops at the line feed instead (the plot has only that one). The R3261 answers TYPE? with
its CF, which is ignored. The R3272 has no PLT but documented plotter commands: the script
sets the plotter output to addressable mode (HCDEV PLT, PLTALK ADRS, PLALL, PLPIC1), which
stays set on the analyzer, sends PLOT and reads until it is quiet (new, untested). Other
models untested.
While a plot is being sent the GPIB bus is busy: other scripts on the same adapter wait or
time out, so don't run them at the same time.

WARNING: the whole plot has to be read in ONE go (16 KB with one trace, 29 KB with two and a
marker). If the PC pauses halfway, the 82357B can not pick it up again, and the analyzer waits
forever with all its keys dead, PRESET included. Only switching it off and on helps then.
So don't interrupt this script while it reads.

Colours: if the plot uses several pens, each pen gets a colour. With a single pen the
script goes by shape: grid, first trace, other traces, display line, text.
Set the PLOT menu (SHIFT, 8) to 8 pens for the best result.
Change PENS or SHAPES below if you want other colours.

Needs:  pip install pyvisa pillow      (pillow comes with matplotlib)
        plus a VISA library (Keysight IO Libraries, NI-VISA).

Copyright (c) 2026, Wilko Bulte, PA1WBU. BSD 2-Clause License.
The PLT command and the HP-GL decoding are based on EasyATE by ShadowStacker,
https://github.com/ShadowStacker/Advantest-R3361A-EasyATE, used under this license:

MIT License

Copyright (c) 2026 ShadowStacker

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
__version__ = "0.3.0"
__date__ = "2026-12-28"
SCRIPT = "advantest_plt.py"

import re
import sys
import time
from collections import Counter
from pathlib import Path

PAPER_W, HEIGHT = 1024.0, 720.0     # the plot's paper, softkey area included
VIEW_W = 900                        # what we show of it
EDGE = 10                           # room above and below
CELL = 16.0                         # from one letter to the next
RAISED = 7.0                        # letters sit this much higher on the screen than on paper
TRACE_POINTS = 100                  # only traces have more points than this

BACK = "#0b0a08"                    # same colours as advantest_screen_dump.py
# with the analyzer's PLOT menu set to 8 pens: 1 grid, 2 text, 3 trace A, 4 trace B,
# 5 display line, 6 marker. With 4 pens the display line has pen 2 and the marker pen 1.
PENS = {1: "#7a6e58", 2: "#e8e0c8", 3: "#ffd000", 4: "#33a8ff",
        5: "#3ccf4e", 6: "#ff8a65", 7: "#f06292", 8: "#9e9e9e"}
SHAPES = {"grid": "#5a5040", "trace": "#ffd000", "other trace": "#33a8ff",
          "display line": "#3ccf4e", "text": "#e8e0c8"}


# ---------------------------------------------------------------- instrument

ONE_READ = 200000                   # more than any plot, so that one read takes all of it


class GpibTrouble(Exception):
    pass


def read_plot(sa, data, size=ONE_READ):
    """One VISA read, appended to `data`. pyvisa's own read_raw() throws away what had
    arrived before an error; here it stays in `data`, so we can tell how far it got."""
    from ctypes import byref, create_string_buffer
    from pyvisa.ctwrapper.types import ViUInt32

    buffer, count = create_string_buffer(size), ViUInt32()
    try:
        sa.visalib.lib.viRead(sa.session, buffer, size, byref(count))
    finally:
        data += buffer.raw[:count.value]


def capture(resource):
    """Send PLT and return the raw HP-GL."""
    import pyvisa
    from pyvisa import constants as C

    try:
        sa = pyvisa.ResourceManager().open_resource(resource)
    except pyvisa.errors.VisaIOError as e:
        raise GpibTrouble(f"while opening {resource}: {e}") from None
    sa.timeout = 5000
    sa.read_termination = None      # the plot is full of line feeds: only EOI ends it
    sa.write_termination = "\n"
    data, step, t0, failed = bytearray(), "setting the delimiter", time.monotonic(), False
    try:
        sa.write("DL4")             # LF + EOI. The power-on delimiter DL3 has no EOI
        step = "asking CF? before the plot"     # is the connection all right?
        sa.query("CF?")
        step = "asking TYPE?"       # U3641 family: the plot ends with LF but no EOI
        typename = ""
        sa.timeout = 1500
        try:
            typename = sa.query("TYPE?").strip().strip("'\"")
            # the R3261 does not know TYPE? but answers with its CF ('00000030.000E+6')
            if not re.fullmatch(r"[A-Za-z]+\d+[A-Za-z]*", typename):
                typename = ""
        except pyvisa.errors.VisaIOError as e:
            if e.error_code != C.StatusCode.error_timeout:
                raise
            sa.write("S2")          # TYPE? unknown here (R3261): clear the syntax error
        sa.timeout = 5000
        lf_ends = typename.upper().startswith("U")
        if typename:
            print(f"TYPE? {typename}" + (": the plot ends at its line feed" if lf_ends else ""))
        if "3272" in typename:
            return bytes(plot_r3272(sa, C, pyvisa))
        step = "sending PLT"
        sa.write("PLT")
        step = "reading the plot"
        t0 = time.monotonic()
        sa.timeout = 60000
        if lf_ends:                 # the U3641 plot has one LF, at the very end
            sa.set_visa_attribute(C.VI_ATTR_TERMCHAR, 0x0A)
            sa.set_visa_attribute(C.VI_ATTR_TERMCHAR_EN, C.VI_TRUE)
        ended = "line feed" if lf_ends else "EOI"
        try:
            read_plot(sa, data)     # once. A second read would not get the rest
        except pyvisa.errors.VisaIOError as e:
            if e.error_code != C.StatusCode.error_timeout:
                raise
            ended = "time-out"
        sa.timeout = 5000
        if lf_ends:
            sa.set_visa_attribute(C.VI_ATTR_TERMCHAR_EN, C.VI_FALSE)
        if data:
            print(f"the plot took {time.monotonic() - t0:.1f} s, {len(data)} bytes, ended by {ended}")
        if data and looks_like_hpgl(data) and not finished(data):
            print("warning: the plot broke off. The analyzer probably hangs: switch it off and on")
            failed = True
            return bytes(data)
        if looks_like_hpgl(data):
            step = "asking CF? after the plot"  # back to ordinary answers?
            sa.query("CF?")
        else:
            sa.write("S2")          # PLT unknown here: clear the syntax error
        return bytes(data)
    except pyvisa.errors.VisaIOError as e:
        failed = True
        if finished(data):          # the plot itself is complete, so keep it
            print(f"warning: the plot is complete, but there was an error while {step}: {e}")
            return bytes(data)
        text = (f"while {step}, after {time.monotonic() - t0:.1f} s and "
                f"{len(data)} bytes of plot: {e}")
        if step == "reading the plot":
            text += "\nThe analyzer probably hangs: switch it off and on"
        raise GpibTrouble(text) from None
    finally:
        try:
            sa.write("DL3")         # back to the power-on delimiter (CR LF, no EOI)
        except Exception:
            if not failed:          # if the connection is gone, one message is enough
                print("warning: could not set the delimiter back to DL3; "
                      "switching the analyzer off and on does that")
        try:                        # front panel back, for this instrument only
            sa.control_ren(C.VI_GPIB_REN_ADDRESS_GTL)
        except Exception:
            pass
        sa.close()


R3272_SETUP = ["HCDEV PLT",     # COPY/HCOPY goes to the plotter (manual p. 8-33)
               "PLTALK ADRS",   # addressable: the controller (this PC) addresses it
               "PLALL",         # everything on the screen, not only the traces
               "PLPIC1"]        # full size, not split


def plot_r3272(sa, C, pyvisa):
    """R3272: no PLT, but documented plotter commands (manual p. 8-32/33). Set the
    plotter output to addressable mode, start it with PLOT and read what it sends
    as listener. How the R3272 ends its plot (EOI, line feeds) is not known yet, so
    read until it stays quiet, and report how it went."""
    for cmd in R3272_SETUP:
        sa.write(cmd)
    print("R3272: " + "; ".join(R3272_SETUP) + "; PLOT")
    sa.write("PLOT")
    data, reads, t0 = bytearray(), 0, time.monotonic()
    sa.timeout = 60000              # the first part may take a while to come
    ended = "time-out"
    while True:
        before = len(data)
        try:
            read_plot(sa, data)
        except pyvisa.errors.VisaIOError as e:
            if e.error_code != C.StatusCode.error_timeout:
                raise
            break                   # quiet: no more is coming
        reads += 1
        if len(data) == before:
            break
        sa.timeout = 5000           # after the first part: stop when it is quiet for 5 s
        if len(data) > 4 * ONE_READ:
            ended = "size limit"
            break
    sa.timeout = 5000
    took = time.monotonic() - t0
    print(f"the plot took {took:.1f} s, {len(data)} bytes in {reads} read(s), "
          f"then {ended}; it ends with {bytes(data[-24:])!r}")
    if looks_like_hpgl(data):
        sa.query("CF?")             # back to ordinary answers?
    else:
        sa.write("S2")
    return data


def looks_like_hpgl(data):
    return re.search(rb"(IN|IP|SC|SP|PU|PD)[ \d,.\-]*;", data) is not None


def finished(data):
    # R3261: the reply ends with "IN;SP0;PU0,0;", 0 and a line feed (the 0 and LF have to be
    # read too, or the analyzer waits). U3641: "IN;SP0;PU0,0;" and the line feed, no 0
    return re.search(rb"SP\s*0?\s*;\s*PU\s*0\s*,\s*0\s*;\s*0?\r?\n$", data) is not None


# ---------------------------------------------------------------- HP-GL

class Plot:
    def __init__(self):
        self.strokes = []           # (pen, line type or None, [(x, y), ...])
        self.letters = []           # (pen, x, baseline y, letter)
        self.pens = []              # pen numbers in the order they are picked up
        self.unknown = Counter()    # HP-GL codes that were skipped
        self.whole = False


def numbers(text):
    return [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)", text)]


def commands(raw):
    """Yield (code, argument text). A label ends with ETX, everything else with a semicolon."""
    text, i = raw.decode("latin-1"), 0
    while True:
        m = re.compile(r"[A-Z]{2}").search(text, i)
        if not m:
            return
        end = text.find("\x03" if m[0] == "LB" else ";", m.end())
        if m[0] == "CS" and end >= 0:       # CS0;LB... - but be safe if the ; is missing
            end = min(end, m.end() + 4)
        if end < 0:
            return
        yield m[0], text[m.end():end]
        i = end + 1


def parse(raw):
    p = Plot()
    x = y = 0.0
    pen, line, down, relative, path = 1, None, False, False, None
    frame, scale = (0.0, 1.0, 0.0, 1.0), None       # left, right, bottom, top

    for code, arg in commands(raw):
        n = [] if code == "LB" else numbers(arg)
        if code in ("PU", "PD", "PA", "PR"):
            if code in ("PU", "PD"):
                down = code == "PD"
            else:
                relative = code == "PR"
            if not down:
                path = None
            if code == "PD" and not n:              # a dot
                if path is None:
                    path = [(x, y)]
                    p.strokes.append((pen, line, path))
                path.append((x, y))
            left, right, bottom, top = scale or frame
            kx, ky = PAPER_W / (right - left), HEIGHT / (top - bottom)
            for a, b in zip(n[::2], n[1::2]):
                old = x, y
                if relative:
                    x, y = x + a * kx, y - b * ky
                else:
                    x, y = (a - left) * kx, HEIGHT - (b - bottom) * ky
                if down:
                    if path is None:
                        path = [old]
                        p.strokes.append((pen, line, path))
                    path.append((x, y))
        elif code == "SP":
            path = None
            pen = int(n[0]) if n else 0
            if pen == 0:
                p.whole = True
            elif pen not in p.pens:
                p.pens.append(pen)
        elif code == "LT":
            path = None
            line = int(n[0]) if n else None
        elif code == "IP":
            if len(n) == 4 and n[0] != n[2] and n[1] != n[3]:
                frame = n[0], n[2], n[1], n[3]
        elif code == "SC":
            scale = tuple(n) if len(n) == 4 and n[0] != n[1] and n[2] != n[3] else None
        elif code == "CP":
            x += CELL * (n[0] if n else 0)
        elif code == "LB":
            for c in arg:
                if c > " ":
                    p.letters.append((pen, x, y - RAISED, c))
                x += CELL
        elif code == "UC":                          # a letter that is drawn: 99 = down, -99 = up
            ux, uy, sign, k = x, y - RAISED, None, 0
            while k < len(n):
                if abs(n[k]) >= 99:
                    sign = [(ux, uy)] if n[k] > 0 else None
                    if sign:
                        p.strokes.append((pen, None, sign))
                    k += 1
                    continue
                dy = n[k + 1] if k + 1 < len(n) else 0
                ux, uy = ux + n[k] * CELL / 6, uy - dy * 2.2
                if sign:
                    sign.append((ux, uy))
                k += 2
            x += CELL
        elif code == "RO" and not any(n):           # rotated by 0 degrees
            pass
        elif code not in ("IN", "IW", "SS", "SA", "CS", "CA", "SR", "SI", "DI", "DR", "VS", "SM"):
            p.unknown[code] += 1
    return p


def kinds(plot):
    """What each stroke probably is, going by its shape. The grid comes before the first trace."""
    out, traces = [], 0
    for _, _, pts in plot.strokes:
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        flat = len(pts) == 2 and abs(y1 - y2) < .01
        if len(pts) > TRACE_POINTS:
            out.append("other trace" if traces else "trace")
            traces += 1
        elif not traces and (flat or len(pts) == 2 and abs(x1 - x2) < .01):
            out.append("grid")
        elif traces and flat and abs(x1 - x2) > 600:    # the graticule is 700 wide
            out.append("display line")
        else:
            out.append("text")
    return out


def report(plot):
    lines = [f"pens used, in this order: {', '.join(map(str, plot.pens)) or 'none'}"]
    of = kinds(plot)
    for pen in sorted(set(plot.pens) | {s[0] for s in plot.strokes} | {t[0] for t in plot.letters}):
        c = Counter(k for k, s in zip(of, plot.strokes) if s[0] == pen)
        words, last = "", None
        for t in plot.letters:
            if t[0] == pen:
                if last and (abs(t[2] - last[1]) > .1 or t[1] - last[0] > CELL + .1):
                    words += " "
                words, last = words + t[3], (t[1], t[2])
        lt = sorted({s[1] for s in plot.strokes if s[0] == pen and s[1] is not None})
        lines.append(f"  pen {pen}: {c['trace'] + c['other trace']} traces, {c['grid']} grid lines, "
                     f"{c['display line']} display lines, {c['text']} other strokes, "
                     f"{sum(t[0] == pen for t in plot.letters)} letters"
                     + (f", line types {lt}" if lt else "") + (f'  "{words[:60]}"' if words else ""))
    if plot.unknown:
        lines.append(f"  HP-GL codes skipped: {dict(plot.unknown)}")
    return "\n".join(lines)


# ---------------------------------------------------------------- picture

def dashes(pts, on=7.0, off=5.0):
    """Cut a path into dashes, for every HP-GL line type other than solid."""
    out, cur, drawing, left = [], [pts[0]], True, on
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        long = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5
        at = 0.0
        while long - at > left:
            at += left
            q = x1 + (x2 - x1) * at / long, y1 + (y2 - y1) * at / long
            if drawing:
                out.append(cur + [q])
            cur, drawing = [q], not drawing
            left = on if drawing else off
        left -= long - at
        if drawing:
            cur.append((x2, y2))
    if drawing and len(cur) > 1:
        out.append(cur)
    return out


def get_font(size):
    from PIL import ImageFont
    for name in ("consola.ttf", "DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                 "Menlo.ttc", "cour.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def render(plot, path, zoom=2):
    """Write a PNG, coloured by pen if there is more than one, and else by shape."""
    from PIL import Image, ImageDraw
    by_pen = len({s[0] for s in plot.strokes} | {t[0] for t in plot.letters}) > 1

    def colour(pen, kind):
        return PENS.get(pen, SHAPES["text"]) if by_pen else SHAPES[kind]

    k = zoom * 2                                    # drawn at twice the size, then reduced
    # wider than VIEW_W if something is drawn further right (U3641: trace status at 800)
    right = max([q[0] for s in plot.strokes for q in s[2]] + [t[1] + CELL for t in plot.letters]
                + [0.0])
    view = min(PAPER_W, max(VIEW_W, right + 2 * EDGE))
    im = Image.new("RGB", (int(view * k), int((HEIGHT + 2 * EDGE) * k)), BACK)
    d, font = ImageDraw.Draw(im), get_font(int(24 * k))
    spot = lambda q: (q[0] * k, (q[1] + EDGE) * k)
    todo = sorted(zip(kinds(plot), plot.strokes), key=lambda s: s[0] != "grid")     # the grid goes below
    for kind, (pen, line, pts) in todo:
        width = round((1.0 if kind == "grid" else 1.5) * k)
        for piece in dashes(pts) if line is not None else [pts]:
            if max(abs(a - b) for q in piece for a, b in zip(q, piece[0])) < .01:   # a dot
                (a, b), r = spot(piece[0]), width / 2
                d.ellipse((a - r, b - r, a + r, b + r), fill=colour(pen, kind))
            else:
                d.line([spot(q) for q in piece], fill=colour(pen, kind), width=width, joint="curve")
    for pen, x, y, c in plot.letters:
        d.text(spot((x + CELL / 2, y)), c, fill=colour(pen, "text"), font=font, anchor="ms")
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(path)
    return "pen" if by_pen else "shape, as there is only one pen"


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(f"{SCRIPT} {__version__} ({__date__})\n"
                 f"usage: python {SCRIPT} 27            (GPIB address)\n"
                 f"       python {SCRIPT} file.plt      (redraw a saved plot)")
    what = sys.argv[1]
    if what.isdigit() or "::" in what:      # an address, or a full VISA resource name
        if what.isdigit() and int(what) > 30:
            sys.exit(f"{what} is not a GPIB address (0 to 30)")
        try:
            raw = capture(f"GPIB0::{what}::INSTR" if what.isdigit() else what)
        except GpibTrouble as e:
            sys.exit(f"{SCRIPT} {__version__}: GPIB error {e}")
        if not looks_like_hpgl(raw):
            sys.exit("No plot came back, so this model or firmware may not know PLT. "
                     + (f"It sent: {raw[:60]!r}" if raw else "It sent nothing."))
        number = what if what.isdigit() else (re.findall(r"::(\d+)", what) or ["x"])[0]
        file = Path(time.strftime(f"PLT_{number}_%Y%m%d_%H%M%S.plt"))
        file.write_bytes(raw)
        print(f"{SCRIPT} {__version__}: saved {file} ({len(raw)} bytes)")
    else:
        file = Path(what)
        if not file.is_file():
            sys.exit(f"{what}: no such file, and not a GPIB address")
        if file.suffix.lower() == ".png":
            sys.exit(f"{what} is a picture. Give the .plt file")
        raw = file.read_bytes()
        if not looks_like_hpgl(raw):
            sys.exit(f"{what} does not contain an HP-GL plot")
    plot = parse(raw)
    if not plot.whole:
        print("warning: the plot stops before its end, so something may be missing")
    print(report(plot))
    png = file.with_suffix(".png")
    how = render(plot, png)
    print(f"saved {png} (coloured by {how})")


if __name__ == "__main__":
    main()

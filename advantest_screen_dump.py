# SPDX-License-Identifier: BSD-2-Clause
#
# BSD 2-Clause License
#
# Copyright (c) 2026, Wilko Bulte, PA1WBU
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice, this
#    list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

"""
advantest_screen_dump.py - "screen plot" of an Advantest spectrum analyzer over GPIB,
version 0.9.52 (see __version__ below; it is also written into every PNG and CSV),
using only normal controller-side queries (works with a Keysight 82357B).

Tested on:  R3261 (should cover the R3261/R3361 series)
            U3641 (should cover its close relatives, e.g. U3641N/PHS, and the
            U4941/U4341/U4342 series: same GPIB commands and screen, manual
            11.9; their TYPE? name is used for the label and file name)
            R3272 (basic support: traces A/B, marker, scale; tested by
                   Jan PA0JMY. Its measurement functions are not handled yet)

Reads the analyzer settings and trace A and/or B (701 points, binary; R3272:
1001 or 501 points) and renders an analyzer-style PNG (optionally also a
CSV with --csv).

CSV and redraw: since 0.9.30 the CSV also holds every setting the script read
from the analyzer, as one JSON comment line ("# settings: {...}") between the
version line and the column names. "--from-csv FILE" redraws such a capture
with the current drawing code, without GPIB. CSVs from older versions have
no settings line; for those only what the trace columns allow is redrawn
(span, REF and dB/div, worked out from the raw values); the marker, RBW/VBW/
SWP, ATT, trace modes and measurement results were never recorded.

Usage examples:
  python advantest_screen_dump.py 27                 all non-blank traces, as they are
  python advantest_screen_dump.py 27 --single        take one fresh sweep first
  python advantest_screen_dump.py 27 -t B -o cal30   only trace B, file cal30.png
  (BLANK traces are always left out unless --keep-blank is given)
  python advantest_screen_dump.py 27 --title "PI6ANH 2387 MHz output"
  python advantest_screen_dump.py 22 -m U3641        force the model
  python advantest_screen_dump.py --from-csv U3641_20261208_144012.csv
                                                     redraw an earlier capture, no GPIB
  python advantest_screen_dump.py 27 --light --format pdf
                                                     light background, PDF (for print)

Model (trace scale) selection, first match wins:
  --model  >  trace length (1001/501 points: R3272)  >  TYPE? "R3272"
  >  "TP?" query (only the U3641 family answers it)
  >  "TYP?" query (R3261 or R3361, e.g. "R3361B"; tested on firmware E20)
  >  comparison of trace and marker readout  >  R3261.
An R3261/R3361 that gives no usable answer to TYP? is shown as "R3261 / R3361"
unless given with --model. A warning is printed if
the trace is more than 1.5 dB off the analyzer's own marker readout.
With the counter on, the readout is labelled CNT (counted frequency).

Principle: the script copies what the analyzer screen shows. It does not
start, change or recompute a measurement. Make sure the screen is right
(e.g. after changing the OBW rate, press the OBW softkey again), then capture.

Measurement modes, shown like the analyzer screen. The analyzers have no
"which measurement is active" query, so each mode is inferred. Only the
R3261/R3361 and U3641 are covered; on the R3272 the script shows the traces
and the normal marker only (its measurement queries partly differ, e.g.
NIM/NIU/NIC/NIF and NIRES? for the noise marker):
  OBW          delta marker width == OBW?. U3641: OBW? gives percentage, OBW
               and Fc. R3261/R3361: OBW? gives only the bandwidth; the rate
               (99 % default, settable on the panel) can't be read, so no
               percentage is shown; the band edges are placed from the trace.
  X dB down    U3641: delta marker at ~0 dB level difference, MKBW? gives X.
  ACP          U3641, POINT and GRAPH: ADJ? (upper/lower ratio) + ADCH?
               (channel spacing). ADJ? keeps its last result after ACP is
               left, so ACP is only accepted if the delta marker is
               2 x CH SPACE wide and its level matches the trace at
               CF -/+ CH SPACE.
  Peak list    U3641: PKLST?/PEAKLIST?.
  Power        U3641 channel / total / average power (MEAS menu):
               - The analyzer shows the result ONLY as a power density in the
                 marker readout (e.g. -78.34 dBm/Hz): the power in the
                 measurement window divided by the window width. The noise
                 marker (Noise/Hz) is part of this measurement; switching it
                 off ends the power measurement.
               - The result in dBm is only available as the display line
                 level (the measurement puts the display line on its
                 result) and via PWCH?. Example: -78.34 dBm/Hz + 10*log10
                 (400 kHz) = -22.3 dBm.
               - PWCH?, PWTOTAL? and PWAVG? return the same value (one result
                 register: the last measurement made), so the script can't
                 tell channel, total or average power apart.
               - Detected as: noise marker on (NOISE?) and display line on
                 (DL?) within 0.25 dB of PWCH?. Which one is worked out from
                 the readout: dBm/Hz + 10*log10(window width) == result ->
                 CH POWER, + 10*log10(span) == result -> TOTAL POWER,
                 + 10*log10(RBW) == result -> AVG POWER (the readout then
                 still shows the total power density; the result is the
                 mean level per RBW), otherwise just POWER. The plot shows the shaded window (if
                 on), "POWER AVG # n" (PWTM?), the marker readout in dBm/Hz as
                 on screen, the display line (dotted green), and - not on the
                 analyzer screen - the result in dBm, e.g. "CH POWER
                 -22.32 dBm", at the display line.
Also on the U3641: the measurement window (WDO?/WDOSRT?/WDOSTP?) is shaded
whenever it is on, and the marker unit follows the noise marker setting
(NOISE?: dBm/Hz, dBuV/Hz, dBc/Hz).
Display line, U3641 and R3261/R3361: DL? -> "on,level"; drawn dotted green
with its level in dBm whenever it is on. With the display line on, the
marker readout is relative to it (REL, in dB; on the U3641 by default);
there is no query for REL/ABS, so the script checks which reading fits the
trace and labels it dB or dBm. On the R3272 DL? returns only the level, so
its display line is not drawn yet.

Needs:  pip install pyvisa matplotlib
        plus a VISA library (Keysight IO Libraries, NI-VISA) or pyvisa-py.
        Default resource is GPIB0::<address>::INSTR; use --resource for
        another board or adapter, and --backend @py for pyvisa-py.
        Tested with a Keysight 82357B. Prologix/AR488 (via pyvisa-py) untested:
        --single needs serial poll, and the end-of-trace read needs EOI.

Notes from testing on a real R3261, U3641 and R3272:
  - Binary trace words arrive HIGH byte first on all three (the manuals say
    low byte first).
  - Power-on delimiter DL3 (CR LF, no EOI) never ends a binary read, so the
    script uses DL0 (CR LF + EOI) and restores DL3 afterwards.
  - R3261: trace value 0..400 spans the whole graticule. At 10 dB/div the
    screen is 8 divisions (DV0) or 12 (DV1); other dB/div settings use 10.
  - U3641: trace value 0..340 over 10 divisions (34 counts per division),
    or 0..2720 after TPF. The script switches to TPF for the read (8x finer)
    and back to TPC afterwards if that is what it found.
  - U3641: MND? (softkey menu) answers 0/1, not OFF/ON as the manual says.
    Going to local always shows the softkey menu again, whatever its state
    was before; nothing can be done about that over GPIB.
  - U3641N with the PHS option (PHS = Japanese Personal Handy-phone System):
    PHS mode switches to zero span, dBuV and an 8-division display. Not
    handled: the script assumes 10 divisions on every U3641. Untested, as
    no unit with this option was available.
  - R3272: 1001 points (TPL) or 501 (TPS), trace value 1792 (bottom grid
    line) .. 14592 (top), 1280 counts per division over 10 divisions. It
    does not know TP? (repeats its previous answer, Jan PA0JMY 28 Dec 2026);
    TYPE? returns "R3272".
  - All models are drawn in the same colours (A yellow, B blue, display line
    dotted green), whatever the analyzer itself uses.
"""
__version__ = "0.9.52"
SCRIPT = "advantest_screen_dump.py"
# Shown in the bottom right corner of every plot; change it to your own
# callsign or name, or override with --call ("" leaves it out).
CALLSIGN = "PA1WBU"

import argparse
import csv
import json
import re
import struct
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DB_PER_DIV = {0: 10.0, 1: 5.0, 2: 2.0, 3: 1.0, 4: 0.5, 5: 0.2, 6: 0.1}
TRIG_RESTORE = {0: "FR", 1: "LI", 2: "VI", 3: "TV", 4: "EX"}   # TM? -> code
TRACE_MODE = {0: "write", 1: "view", 2: "blank", 3: "norm", 4: "A-DL", 5: "A-B", 6: "B-A"}
GRID_L, GRID_R = 0.06, 0.97          # graticule edges, figure fractions
COLOURS = {"A": "#ffd000", "B": "#33a8ff"}   # yellow, blue

# Colour themes: "dark" looks like the analyzer screen (default), "light"
# (--light) is for printing and articles: A red, B blue. Same layout, only
# the colours differ.
THEMES = {
    "dark":  {"bg": "#0b0a08", "fg": "#e8e0c8", "grid": "#5a5040",
              "A": "#ffd000", "B": "#33a8ff", "dline": "#3ccf4e",
              "window": "#3a6ea5", "window_alpha": 0.35, "brand": "#d7192d",
              "hilite": "#3a3018"},
    "light": {"bg": "#ffffff", "fg": "#1a1a1a", "grid": "#8c8c8c",
              "A": "#d01818", "B": "#1f5fbf", "dline": "#1a8f35",
              "window": "#3a6ea5", "window_alpha": 0.18, "brand": "#c8102e",
              "hilite": "#f8dede"},
}
FORMATS = ("png", "pdf")
NUM = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def num(s, idx=0):
    vals = NUM.findall(s)
    return float(vals[idx]) if len(vals) > idx else None


def fmt_freq(f):
    if f is None:
        return "?"
    for div, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz")):
        if abs(f) >= div:
            return f"{f / div:.6g} {unit}"
    return f"{f:.6g} Hz"


def fmt_freq_full(f):
    """Footer frequencies: all the digits the value has, to 1 Hz (R3272:
    CENTER 3.999992 GHz; 30 MHz stays 30 MHz)."""
    if f is None:
        return "?"
    f = round(f)
    for div, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz")):
        if abs(f) >= div:
            return f"{f / div:.10g} {unit}"
    return f"{f:.10g} Hz"


def fmt_freq7(f):
    """7 significant digits, trailing zeros kept, like the analyzer readout
    (1.000000 GHz, 30.00006 MHz)."""
    if f is None:
        return "?"
    for div, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz"), (1, "Hz")):
        if abs(f) >= div or div == 1:
            v = f / div
            ints = len(str(int(abs(v)))) if abs(v) >= 1 else 1
            return f"{v:.{max(0, 7 - ints)}f} {unit}"


def fmt_peak_freq(f, span=None, coarsest=None):
    """Peak list frequency: unit per entry, numbers right-aligned. Screen at
    2 MHz span: 1 kHz steps (1.000031 GHz, 999.969 MHz, 30.009 MHz),
    100 kHz span: 100 Hz steps (999.9901 MHz, 1.0000099 GHz). PEAKLIST?
    gets finer at narrower spans (100 kHz: 100 Hz, 20 kHz: 10 Hz), so the
    resolution follows the span: the decade at or below span / 1000, but never
    coarser than `coarsest` (marker: 100 kHz; full span: U3641 123.4 MHz,
    R3261 133.7 MHz and 1.0080 GHz)."""
    import math
    res = 1e3
    if span and span > 0:
        res = 10 ** math.floor(math.log10(span / 1000))
    if coarsest:
        res = min(res, coarsest)
    for div, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz"), (1, "Hz")):
        if abs(f) >= div or div == 1:
            dec = max(0, round(math.log10(div / res)))
            return f"{f / div:.{dec}f} {unit}"


def fmt_time(t):
    if t is None:
        return "?"
    if t >= 1:
        return f"{t:.3g} s"
    if t >= 1e-3:
        return f"{t * 1e3:.3g} ms"
    return f"{t * 1e6:.3g} us"


# ---------------------------------------------------------------- GPIB side

def parse_trace_mode(r):
    """TA?/TB? return trace mode #1 and #2. Seen on a real R3261 as two
    digits run together ("02" = write + averaging); also accept "0,2".
    The U3641 packs them into one integer: lower byte = mode, upper byte =
    1 max hold / 2 averaging, so write + max hold comes back as 256."""
    parts = [p for p in re.split(r"[,\s]+", r.strip()) if p]
    if len(parts) >= 2:
        return int(float(parts[0])), int(float(parts[1]))
    try:
        v = int(float(parts[0]))
    except (IndexError, ValueError):
        v = None
    if v is not None and v >= 256:
        return v % 256, v // 256
    d = re.sub(r"\D", "", r)
    if len(d) >= 2:
        return int(d[-2]), int(d[-1])
    return (int(d) if d else 0), 0


def trace_points(raw):
    """Number of trace points from the length of a binary read: 701
    (R3261/R3361/U3641), or 1001 / 501 (R3272, set with TPL/TPS)."""
    for n in (1001, 701, 501):
        if len(raw) >= 2 * n:
            return n
    return 0


def decode_trace(raw, limit=400):
    """N words, HIGH byte first (N from the length, see trace_points). Fall
    back to searching byte order/offset only if that doesn't give N values in
    0..limit (over-range included)."""
    n = trace_points(raw)
    if n and n != 701:
        limit = max(limit, 16383)     # R3272: 1792..14592 (+ over-range)
    if n:
        pts = list(struct.unpack(f">{n}H", raw[:2 * n]))
        if all(0 <= p <= limit for p in pts):
            return pts
    best = None
    for off in (0, 1, 2):
        if not n or len(raw) < off + 2 * n:
            continue
        for order, name in (("<", "low byte first"), (">", "high byte first")):
            pts = list(struct.unpack(f"{order}{n}H", raw[off:off + 2 * n]))
            ok = sum(0 <= p <= limit for p in pts)
            if best is None or ok > best[0]:
                best = (ok, pts, f"{name}, offset {off}")
    if best is None:
        raise RuntimeError(f"short trace read: {len(raw)} bytes")
    ok, pts, how = best
    print(f"warning: trace decoded as {how}: {ok}/{n} points in 0..{limit}")
    return [min(max(p, 0), limit) for p in pts]


def acquire(addr, traces="auto", single=False, keep_blank=False, known=None,
            resource=None, backend=""):
    import pyvisa
    from pyvisa import constants as C

    rm = pyvisa.ResourceManager(backend)        # "" = system VISA, "@py" = pyvisa-py
    sa = rm.open_resource(resource or f"GPIB0::{addr}::INSTR")
    sa.timeout = 10000
    sa.read_termination = "\n"
    sa.write_termination = "\n"

    def q(cmd):
        return sa.query(cmd).strip()

    # Note: the U3641 shows its softkey menu again on go-to-local, even if it
    # was switched off (MND OFF before GTL does not help), so nothing is done.
    try:
        return _acquire(sa, q, traces, single, keep_blank, known)
    finally:
        try:
            sa.write("DL3")  # back to the power-on delimiter (CR LF, no EOI)
        except Exception:
            pass
        try:  # give the front panel back (REMOTE LED off)
            sa.control_ren(C.VI_GPIB_REN_ADDRESS_GTL)
        except Exception:
            pass
        sa.close()


def single_sweep(sa, q, swp):
    trig = int(num(q("TM?")) or 0)
    sa.write("S2")            # clear status byte
    sa.write("SI")            # single sweep
    limit = time.time() + max(15.0, 3 * (swp or 0) + 10)
    while time.time() < limit:
        if sa.read_stb() & 0x04:   # bit 2: sweep completed
            break
        time.sleep(0.05)
    else:
        print("warning: no sweep-end status seen, reading trace anyway")
    return trig


def parse_onoff(r):
    """U3641 offset answers, e.g. REFOFS? '1, 000010.0E+0' (on, 10 dB) or
    FROFS? '0  0000000000000E+0' (off). Returns the value when on, else None."""
    m = re.match(r"\s*([01])[\s,]+([-+0-9.Ee]+)", r or "")
    if not m or m.group(1) != "1":
        return None
    try:
        return float(m.group(2))
    except ValueError:
        return None


def try_query(sa, q, cmd, timeout_ms=1500):
    """Query that may not exist on this model: None on timeout."""
    import pyvisa
    old = sa.timeout
    sa.timeout = timeout_ms
    try:
        return q(cmd)
    except pyvisa.errors.VisaIOError:
        return None
    finally:
        sa.timeout = old


def detect_obw(sa, q, s):
    """OBW mode has no state query, but in OBW mode the analyzer puts a delta
    marker across the occupied band, so delta-marker frequency == OBW. Only
    then is OBW? trusted. Returns (percent, obw_Hz, fc_Hz) or None.
    U3641: OBW? -> percentage, OBW, Fc (manual 11.9). Fc may be missing on
    other models; percent may be missing too."""
    mf, _, mode = s["marker"]
    if mode != 2 or not mf:
        return None
    r = try_query(sa, q, "OBW?")
    if r is None:
        sa.write("S2")
        return None
    vals = [float(v) for v in NUM.findall(r)]
    pct = obw = fc = None
    if len(vals) >= 3:
        pct, obw, fc = vals[:3]
    elif len(vals) == 2:
        obw, fc = vals
    elif len(vals) == 1:
        obw = vals[0]
    if not obw or abs(obw - abs(mf)) > 0.02 * obw:
        return None
    if fc is not None and not (s["start"] <= fc <= s["stop"]):
        fc = None
    return pct, obw, fc


def detect_acp(sa, q, s):
    """U3641 ACP POINT. There is no ACP state query; ADJ? returns the upper
    and lower adjacent-channel power ratios (dB re. the centre channel),
    ADCH? the channel spacing, ADBS? the channel bandwidth. Only trusted
    if ADJ? gives two levels and ADCH? a spacing that fits in the span.
    ADJ? keeps returning the last result after ACP is left, so it is only
    trusted when the marker looks like ACP POINT's: a delta marker about
    CH SPACE + BS away from the reference (seen: -51 kHz at 25 + 25 kHz).
    Returns (up_dB, low_dB, chsp_Hz, bw_Hz) or None."""
    mf, _, mode = s["marker"]
    if mode != 2 or not mf:
        return None
    r = try_query(sa, q, "ADJ?")
    if r is None:
        sa.write("S2")
        return None
    vals = [float(v) for v in NUM.findall(r)]
    if len(vals) < 2:
        return None
    up, low = vals[:2]
    if not (-200 < up < 50 and -200 < low < 50):
        return None
    chsp = num(try_query(sa, q, "ADCH?") or "")
    bw = num(try_query(sa, q, "ADBS?") or "")
    if not chsp or chsp <= 0 or 2 * chsp > s["stop"] - s["start"]:
        return None
    tol = 2 * (s["stop"] - s["start"]) / 700 + 0.02 * chsp
    if abs(abs(mf) - 2 * chsp) > tol:
        return None
    return up, low, chsp, bw


def fc_none(obw):
    return obw[2] is None


def obw_centre(lv, start, stop, bw):
    """Centre of the band with equal power tails whose width is closest to bw
    (the rate itself is unknown on the R3261)."""
    best = None
    for k in range(500, 9999, 5):          # 50.0 .. 99.9 %
        e = obw_edges(lv, start, stop, k / 100)
        if e:
            d = abs((e[1] - e[0]) - bw)
            if best is None or d < best[0]:
                best = (d, (e[0] + e[1]) / 2)
    return best[1] if best else None


def obw_edges(lv, start, stop, pct):
    """OBW band edges from the trace (R3261: OBW? gives no Fc): the points
    with (100 - pct)/2 % of the total power on either side."""
    p = [10 ** (v / 10) for v in lv]
    tot = sum(p)
    if tot <= 0:
        return ()
    tail = tot * (100 - pct) / 200
    n = len(lv)
    acc, lo = 0.0, 0
    for i, v in enumerate(p):
        acc += v
        if acc >= tail:
            lo = i
            break
    acc, hi = 0.0, n - 1
    for i in range(n - 1, -1, -1):
        acc += p[i]
        if acc >= tail:
            hi = i
            break
    f = lambda i: start + (stop - start) * i / (n - 1)
    return f(lo), f(hi)


def check_acp(s, levels, start, stop):
    """ADJ? keeps its last result, so check that the marker readout fits ACP:
    the analyzer's delta marker reads level(CF - CH SP) - level(CF + CH SP)
    on the trace it uses (A in POINT, B in GRAPH). Otherwise it's not ACP."""
    ml = s["marker"][1]
    chsp = s["acp"][2]
    cf = s["cf"]
    for t in ("B", "A"):
        n = len(levels.get(t, ()))
        if t not in levels:
            continue
        idx = [round((f - start) / (stop - start) * (n - 1)) for f in (cf - chsp, cf + chsp)]
        if all(0 <= i < n for i in idx):
            if abs(levels[t][idx[0]] - levels[t][idx[1]] - ml) <= 2.0:
                return s["acp"]
    return None



def detect_acp_graph(s, data, levels, start, stop):
    """U3641 ACP GRAPH: the channel power (dB re. the total) is put in trace
    B (VIEW); B's first and last half channel stay at raw 0. The delta
    marker sits on B, its reference is the top line (0 dB = total power) at
    CF, so the delta level equals B's own value at the marker. Seen: B
    -6.47 at -26 kHz, readout "MKR delta -26 kHz" top left of the screen."""
    m = s.get("marker")
    if (s.get("model") != "U3641" or not m or None in m[:2] or m[2] != 2
            or "B" not in data or not str(s.get("modes", {}).get("B", "")).startswith("view")):
        return False
    raw = data["B"]
    if raw[0] != 0 or raw[-1] != 0 or not any(raw):
        return False
    mf, ml, _ = m
    fm = s["cf"] + mf
    n = len(raw)
    if not start <= fm <= stop:
        return False
    i = round((fm - start) / (stop - start) * (n - 1))
    lv = levels["B"]
    return any(abs(lv[j] - ml) <= 0.3 for j in (i - 1, i, i + 1) if 0 <= j < n)

NOISE_UNIT = {1: "dBm/Hz", 2: "dBµV/Hz", 3: "dBc/Hz"}

# UN? (also UNIT?, AUNITS?) on the R3261/R3361 and the U3641, checked on both
# (14 Dec 2026). Codes 0-4 are the same on both; the level scale, REF, marker,
# display line and peak list all follow the active unit. The linear units
# (U3641 5 = V, 6 = W) and the R3261's 5 = dB are not drawn.
LEVEL_UNIT = {0: "dBm", 1: "dBmV", 2: "dBµV", 3: "dBµV EMF", 4: "dBpW"}
UNIT_REFUSED = {"R3261": {5: "dB"}, "R3361": {5: "dB"}, "U3641": {5: "V", 6: "W"}}


def read_u3641_extras(sa, q, s):
    """Noise marker unit (NOISE? -> mode, ...), measurement window (WDO?,
    WDOSRT?, WDOSTP?), display line (DL? -> on, level) and the power
    measurement. There's no query for 'power measurement active', but it
    sets the display line to its result (PWCH?), so that is the test."""
    r = try_query(sa, q, "NOISE?")
    if r is not None:
        v = NUM.findall(r)
        s["noise"] = int(float(v[0])) if v else 0
    r = try_query(sa, q, "WDO?")
    if r is not None and num(r) == 1:
        a, b = num(try_query(sa, q, "WDOSRT?") or ""), num(try_query(sa, q, "WDOSTP?") or "")
        if a is not None and b is not None and b > a:
            s["window"] = (a, b)
    r = try_query(sa, q, "DL?")
    if r is not None:
        v = [float(x) for x in NUM.findall(r)]
        if len(v) >= 2 and v[0] == 1:
            s["dline"] = v[1]
    if s["dline"] is not None and s["noise"]:
        pw = num(try_query(sa, q, "PWCH?") or "")
        avg = num(try_query(sa, q, "PWTM?") or "")
        if pw is not None and abs(pw - s["dline"]) <= 0.25:
            s["power"] = (pw, int(avg) if avg else None, power_kind(s, pw))


def power_kind(s, pw):
    """Which power measurement: the dBm/Hz readout times the bandwidth it
    was spread over gives the result. Window width -> channel power, span ->
    total power, RBW -> average power (the readout is then the total power
    density; the result is the mean level per RBW). Else just 'POWER'."""
    import math
    ml = s["marker"][1] if s.get("marker") else None
    if ml is None or s["noise"] not in (1, 2):    # dBm/Hz or dBuV/Hz
        return "POWER"
    for bw, name in ((s["window"][1] - s["window"][0] if s["window"] else None, "CH POWER"),
                     (s["span"], "TOTAL POWER"),
                     (s.get("rbw"), "AVG POWER")):
        if bw and abs(ml + 10 * math.log10(bw) - pw) <= 0.3:
            return name
    return "POWER"


def read_r3272_markers(sa, q, s):
    """R3272 delta marker and multi-markers (manual p. 8-29). MLSF?/MLSL? give
    10 frequencies and levels relative to the reference marker (0,0 = unused),
    then the reference marker itself, absolute (Jan PA0JMY, 28 Dec 2026:
    -25 kHz/-27.10 dB, +25 kHz/-29.55 dB, 0 x 8, 3.999992 GHz/-7.5 dBm)."""
    def nums(r):
        try:
            return [float(x) for x in r.split(",")]
        except (AttributeError, ValueError):
            return None
    multi = try_query(sa, q, "MLT?")
    fr, lv = nums(try_query(sa, q, "MLSF?")), nums(try_query(sa, q, "MLSL?"))
    if not fr or not lv or len(fr) != 11 or len(lv) != 11:
        return None
    marks = [(i + 1, f, l) for i, (f, l) in enumerate(zip(fr[:10], lv[:10])) if f or l]
    return {"ref": (fr[10], lv[10]), "marks": marks,
            "multi": multi is not None and num(multi) == 1}


def read_peaklist(sa, q):
    """U3641 peak list (MEAS1 > peak list). PKLST? = OFF/ON, PKN? = number
    of peaks, PEAKLIST? = frequency + level per peak (manual 11.9, PC-24).
    Returns [(freq_Hz, level_dBm), ...] or None."""
    import pyvisa
    r = try_query(sa, q, "PKLST?")
    if r is None or not (("ON" in r.upper() and "OFF" not in r.upper()) or num(r) == 1):
        return None
    cnt = None
    for cmd in ("PKN?", "PKL?"):
        r = try_query(sa, q, cmd)
        if r is not None and num(r) is not None:
            cnt = int(num(r))
            break
    if not cnt:
        return None
    sa.write("PEAKLIST?")
    vals, old = [], sa.timeout
    sa.timeout = 2000
    try:
        while len(vals) < 2 * cnt:      # one line per peak, or all on one line
            try:
                line = sa.read()
            except pyvisa.errors.VisaIOError:
                break
            vals += [float(v) for v in NUM.findall(line)]
    finally:
        sa.timeout = old
    peaks = list(zip(vals[0::2], vals[1::2]))[:cnt]
    return peaks or None


_QUIET = {}    # messages already shown in this run (--repeat)


def _acquire(sa, q, traces, single, keep_blank=False, known=None):
    sa.write("DL0")   # CR LF + EOI: ends ASCII and binary reads
    sa.write("HD0")   # headers off

    # Model fingerprint: the U3641 knows TP? (trace resolution, 0 = 0..340,
    # 1 = 0..2720). The R3261/R3361 and the R3272 don't (time-out or echo,
    # syntax error cleared with S2); TYPE? then finds the R3272.
    s = {"probe": None, "tp": None}
    if known not in ("R3261", "R3361"):
        # These Advantests answer a query they don't know by repeating their
        # previous answer (R3261 TYPE? -> its CF; R3272 PLT -> 'R3272'). An old
        # '0' or '1' left over from MN?/CN? would then look like a U3641 TP?
        # answer, so ask CF? first: TP? answering the same means "unknown".
        before = (try_query(sa, q, "CF?") or "").strip()
        r = try_query(sa, q, "TP?")
        if r is not None and r.strip() == before:
            r = None
        tp = num(r) if r is not None else None
        if tp in (0, 1):
            s["probe"], s["tp"] = "U3641", int(tp)
            r = try_query(sa, q, "TYPE?")
            if r and "3272" in r:
                s["probe"], s["tp"] = "R3272", None
            # TYPE? names the product: 'U3641' on the U3641; the U4941/U4341/
            # U4342 family (same commands and screen, manual 11.9) gives its
            # own name, used for the label and the file name
            elif r and re.fullmatch(r"U\d{4}[A-Z]*", r.strip()):
                s["typename"] = r.strip()
        else:
            # R3272: no TP?, but TYPE? 'R3272'. The R3261 repeats the CF (an
            # echo never matches), or times out
            r = try_query(sa, q, "TYPE?")
            sa.write("S2")
            if r and "3272" in r:
                s["probe"] = "R3272"
            elif known is None:
                s["probe"] = "R3261"
                # TYP? (found in ShadowStacker's EasyATE notes) names the
                # exact model: 'R3261B', 'R3361B'. Anything that isn't such a name
                # is an echo or an unknown command, and then it stays "R3261 / R3361"
                r = (try_query(sa, q, "TYP?") or "").strip()
                if re.fullmatch(r"R3[23]61[A-Z]?", r):
                    s["probe"], s["typename"] = r[:5], r
                else:
                    sa.write("S2")

    s.update({
        "cf": num(q("CF?")),
        "span": num(q("SP?")),
        "start": num(q("FA?")),
        "stop": num(q("FB?")),
        "ref": num(q("RL?")),
        "dbdiv": DB_PER_DIV.get(int(num(q("DD?")) or 0), 10.0),
        "rbw": num(q("RB?")),
        "vbw": num(q("VB?")),
        "swp": num(q("SW?")),
        "att": num(q("AT?")),
    })
    guess = s["probe"] or known
    if guess == "U3641":
        s["dv"] = None    # U3641: DV? is not divisions (last data entry value)
    else:
        r = try_query(sa, q, "DV?")       # R3261 display divisions; not on all models
        s["dv"] = int(num(r) or 0) if r is not None else None
        if r is None:
            sa.write("S2")
    s["unit"] = "dBm"
    if guess in ("R3261", "R3361", "U3641"):   # R3272: unit codes unknown, not asked
        r = try_query(sa, q, "UN?")
        code = int(num(r)) if r is not None and num(r) is not None else None
        if r is None:
            sa.write("S2")
        elif code in UNIT_REFUSED.get(guess, {}):
            sys.exit(f"the level unit is set to {UNIT_REFUSED[guess][code]}: only the "
                     f"log units ({', '.join(LEVEL_UNIT.values())}) are supported. "
                     "Select one of those on the analyser and capture again.")
        elif code in LEVEL_UNIT:
            s["unit"] = LEVEL_UNIT[code]
    s["refofs"] = s["frofs"] = None
    # reference level offset: RL?, the trace and the marker already include it;
    # the U3641 screen shows "REF OFS 10.0 dB" top left in the graticule. RO?
    # is in both manuals (U3641 answer '1, 000010.0E+0'). Frequency offset:
    # CF?, FA?/FB? and MF? already include it (U3641 test, 100 MHz offset);
    # shown top left as "FOFS" on the U3641. U3641 FROFS?, R3261/R3361 FO?
    # (manual: 1=ON/0=OFF + frequency).
    queries = []
    if guess in ("R3261", "R3361", "U3641"):
        queries.append(("refofs", "RO?"))
        queries.append(("frofs", "FROFS?" if guess == "U3641" else "FO?"))
    for key, cmd in queries:
        r = try_query(sa, q, cmd)
        if r is None:
            sa.write("S2")
        else:
            s[key] = parse_onoff(r)
    modes, s["modes"] = {}, {}
    for t in "AB":
        r = q(f"T{t}?")
        mode, extra = parse_trace_mode(r)
        modes[t] = mode
        label = TRACE_MODE.get(mode, str(mode))
        if extra == 1:
            label += "+max hold"
        elif extra == 2:
            label += "+avg"
        s["modes"][t] = label

    wanted = [t for t in "AB" if traces == "auto" or t in traces]
    if not keep_blank:
        skipped = [t for t in wanted if modes[t] == 2]
        wanted = [t for t in wanted if modes[t] != 2]
        if skipped and _QUIET.get("blank") != skipped:   # once per run, not per capture
            print(f"skipping blank trace(s): {', '.join(skipped)}")
            _QUIET["blank"] = skipped
    if not wanted:
        sys.exit("nothing to plot: all requested traces are BLANK (use --keep-blank)")

    trig = None
    if single:
        trig = single_sweep(sa, q, s["swp"])

    mn = num(q("MN?"))
    s["marker"] = None
    s["counter"] = False
    if mn:  # 1 = normal, 2 = delta
        s["marker"] = (num(q("MF?")), num(q("ML?")), int(mn))
        cn = try_query(sa, q, "CN?")   # R3261: 1/0, U3641: ON/OFF
        if cn is not None:
            u = cn.upper()
            s["counter"] = ("ON" in u and "OFF" not in u) or num(cn) == 1
        s["obw"] = detect_obw(sa, q, s)
        s["acp"] = None
        if not s["obw"] and s["tp"] is not None:
            s["acp"] = detect_acp(sa, q, s)
        s["xdb"] = None
        # X dB down (REL) puts both markers at the same level, so the delta
        # level is ~0 dB; anything else is an ordinary delta marker.
        if (not s["obw"] and not s["acp"] and int(mn) == 2 and s["tp"] is not None
                and s["marker"][1] is not None and abs(s["marker"][1]) <= 1.5):
            r = try_query(sa, q, "MKBW?")      # U3641: X of X dB down
            if r is not None and num(r) is not None:
                s["xdb"] = num(r)


    s["peaklist"] = read_peaklist(sa, q) if s["tp"] is not None else None
    s.update(noise=0, window=None, dline=None, power=None)
    if s["tp"] is not None:   # U3641 only (the R3261/R3272 would time out or differ)
        read_u3641_extras(sa, q, s)
    else:                     # R3261 also has DL? -> "on,level" (R3272: level only, ignored)
        r = try_query(sa, q, "DL?")
        v = [float(x) for x in NUM.findall(r or "")]
        if len(v) >= 2 and v[0] == 1:
            s["dline"] = v[1]

    # U3641: read the trace at 0..2720 (TPF) instead of 0..340, then restore
    s["tpf"] = s["tp"] is not None
    if s["tp"] == 0:
        sa.write("TPF")
    data = {}
    try:
        for t in wanted:
            sa.write(f"TB{t}?")
            sa.read_termination = None  # binary: end on EOI only
            raw = sa.read_raw()
            sa.read_termination = "\n"
            data[t] = decode_trace(raw, 4000 if s["tpf"] else 400)
    finally:
        if s["tp"] == 0:
            sa.write("TPC")

    # R3272 delta marker: reference and multi-markers. Recognised by TYPE? or,
    # when -m skipped that, by its 1001/501-point traces
    r3272 = s.get("probe") == "R3272" or any(len(v) in (1001, 501) for v in data.values())
    s["mlist"] = (read_r3272_markers(sa, q, s)
                  if r3272 and s.get("marker") and s["marker"][2] == 2 else None)

    if trig is not None and trig in TRIG_RESTORE:
        sa.write(TRIG_RESTORE[trig])   # back to the trigger mode we found
    return s, data


# ---------------------------------------------------------------- rendering

# ---------------------------------------------------------------- models

# Trace counts at the top graticule line and number of divisions per model.
# R3261/R3361: 0..400; at 10 dB/div 8 divisions (DV0) or 12 (DV1), else 10.
# U3641:       0..340 over 10 divisions (34 counts/div); measured from two
#              captures of a 1 GHz carrier at REF 0 and REF -19.7 dBm.
# R3272:       1792 (bottom line) .. 14592 (top line), 10 divisions,
#              1280 counts/div; 1001 or 501 points.
def _r3261_ndiv(s):
    return {0: 8, 1: 12}.get(s.get("dv", 0), 10) if s["dbdiv"] == 10.0 else 10


MODELS = {
    "R3261": {"full": lambda s: 400, "ndiv": _r3261_ndiv},
    "R3361": {"full": lambda s: 400, "ndiv": _r3261_ndiv},
    # U3641: 0..340 (TPC) or 0..2720 (TPF, used by this script when it can)
    "U3641": {"full": lambda s: 2720 if s.get("tpf") else 340, "ndiv": lambda s: 10},
    # R3272 (manual fig. 8-1): 1792 (bottom line) .. 14592 (top line), 10 div,
    # 1001 or 501 points. Verified on a real unit at 10 dB/div.
    "R3272": {"full": lambda s: 14592, "bot": 1792, "ndiv": lambda s: 10},
}

def near_marker(levels, i, ml, w=3):
    """Index within +-w points of i whose level is closest to the marker
    readout. The counter reports the counted frequency, which can sit a few
    trace points away from where the marker actually is on the trace."""
    lo, hi = max(0, i - w), min(len(levels) - 1, i + w)
    return min(range(lo, hi + 1), key=lambda j: abs(levels[j] - ml))


def levels_for(model, s, pts):
    m = MODELS[model]
    full, ndiv = m["full"](s), m["ndiv"](s)
    per_div = (full - m.get("bot", 0)) / ndiv
    return [s["ref"] - (full - p) / per_div * s["dbdiv"] for p in pts], ndiv


def marker_error(model, s, data):
    """dB difference between the trace level at the marker and the analyzer's
    own marker readout (normal marker only); None if it can't be checked."""
    if not s.get("marker") or s["start"] is None or s["stop"] <= s["start"]:
        return None
    mf, ml, mode = s["marker"]
    if mode != 1 or mf is None or ml is None or not s["start"] <= mf <= s["stop"]:
        return None
    npts = len(next(iter(data.values())))
    i = round((mf - s["start"]) / (s["stop"] - s["start"]) * (npts - 1))
    # With the display line on, the U3641 and R3261 can show the marker relative to it
    # (REL, the default): readout = level - display line. No query for this,
    # so check which reading fits the trace.
    dl = s.get("dline") if not s.get("noise") else None
    errs, rel = [], False
    for pts in data.values():
        lv = levels_for(model, s, pts)[0]
        ea = abs(lv[near_marker(lv, i, ml)] - ml)
        er = abs(lv[near_marker(lv, i, ml + dl)] - (ml + dl)) if dl is not None else 1e9
        errs.append(min(ea, er))
        rel = rel or er < ea
    s["mrel"] = rel
    return min(errs)


def choose_model(s, data, address, forced=None):
    """--model > trace length > TYPE? > TP? probe > TYP? > marker comparison > R3261."""
    npts = len(next(iter(data.values()))) if data else 701
    if forced:
        model, how = forced, "given"
    elif npts != 701:      # only the R3272 has 1001/501-point traces
        model, how = "R3272", f"detected from trace length ({npts} points)"
    elif s.get("probe") == "R3272":
        model, how = "R3272", "detected via TYPE? query"
    elif s.get("probe") in ("R3261", "R3361") and s.get("typename"):
        model, how = s["probe"], "detected via TYP? query"
    elif s.get("probe"):
        model, how = s["probe"], ("no answer to TP?" if s["probe"] == "R3261"
                                  else "detected via TP? query")
    else:
        errs = {m: marker_error(m, s, data) for m in ("R3261", "U3641")}
        if all(e is not None for e in errs.values()):
            model, how = min(errs, key=errs.get), "detected from marker"
        else:
            model, how = "R3261", "default"
    err = marker_error(model, s, data)
    if err is not None and err > 1.5:
        print(f"warning: trace is {err:.1f} dB off the marker readout - "
              f"wrong model? (using {model}, {how})")
    return model, how


def xdb_points(lv, start, stop, width_hz):
    """Where on the trace is the band exactly width_hz wide? Search the drop
    d below the highest point at which the two (interpolated) crossings are
    width_hz apart. Returns (f_left, f_right, level) or None. Used for X dB
    down: the analyzer's delta-marker frequency is that width."""
    n = len(lv)
    step = (stop - start) / (n - 1)
    p = max(range(n), key=lambda i: lv[i])
    pk = lv[p]

    def crossings(y):
        i = p
        while i > 0 and lv[i] > y:
            i -= 1
        j = p
        while j < n - 1 and lv[j] > y:
            j += 1
        if lv[i] > y or lv[j] > y:
            return None
        fl = i + (y - lv[i]) / (lv[i + 1] - lv[i]) if lv[i + 1] != lv[i] else i
        fr = j - (y - lv[j]) / (lv[j - 1] - lv[j]) if lv[j - 1] != lv[j] else j
        return start + fl * step, start + fr * step

    best = None
    d = 0.05
    while d < 60:
        c = crossings(pk - d)
        if c:
            err = abs((c[1] - c[0]) - width_hz)
            if best is None or err < best[0]:
                best = (err, c[0], c[1], pk - d)
        d += 0.05
    if best is None or best[0] > max(2 * step, 0.1 * width_hz):
        return None
    return best[1], best[2], best[3]


def draw_peaklist(fig, ax, peaks, yf, y0, mono, fg, grid, colour, start, stop, n, lv,
                  hilite="#3a3018", unit="dBm"):
    """Table under the graticule like the analyzer's PEAK LIST (N); all
    entries, two columns of up to 10 rows. Entry 1 highlighted and marked."""
    from matplotlib.patches import Rectangle
    ftxt = [fmt_peak_freq(f, stop - start) for f, _ in peaks]
    fw = max(len(t) for t in ftxt)      # right-aligned, as on the screen
    fcol = {round(f): t.rjust(fw) for (f, _), t in zip(peaks, ftxt)}
    fig.text(0.5, yf(y0), f"PEAK LIST ({len(peaks)})", ha="center",
             **{**mono, "color": colour, "fontweight": "bold"})
    rows = 10 if len(peaks) > 10 else len(peaks)
    cols = [(GRID_L, peaks[:rows], 1), (0.53, peaks[rows:2 * rows], rows + 1)]
    small = {**mono, "fontsize": 10}
    for x0, chunk, first in cols:
        if not chunk:
            continue
        fig.text(x0, yf(y0 + 0.3), "No.  Frequency          Level",
                 **{**small, "color": grid})
        for k, (f, l) in enumerate(chunk):
            y = yf(y0 + 0.52 + 0.21 * k)
            if first + k == 1:
                fig.patches.append(Rectangle((x0 - 0.005, y - 0.006), 0.43, 0.21 / fig.get_figheight(),
                                             transform=fig.transFigure, color=hilite, zorder=0))
            fig.text(x0, y, f"{first + k:>2}:  {fcol[round(f)]:<16} {l:7.2f} {unit}",
                     **{**small, "color": colour if first + k == 1 else fg})
    f1, l1 = peaks[0]
    if start <= f1 <= stop:
        i = near_marker(lv, round((f1 - start) / (stop - start) * (n - 1)), l1)
        ax.plot(i, lv[i], marker="D", color=colour, ms=7, mfc="none", mew=1.5, zorder=4)


def render(s, data, base, title=None, brand=True, write_csv=False, callsign=CALLSIGN,
           theme="dark", fmt="png"):
    th = THEMES[theme]
    COLOURS = {"A": th["A"], "B": th["B"]}
    n = len(next(iter(data.values())))
    start, stop = s["start"], s["stop"]
    ref, dbdiv = s["ref"], s["dbdiv"]
    freqs = [start + (stop - start) * i / (n - 1) for i in range(n)]
    levels = {t: levels_for(s["model"], s, pts)[0] for t, pts in data.items()}
    unit = s.get("unit") or "dBm"     # active level unit (CSVs before 0.9.36: dBm)
    if s.get("acp"):
        s["acp"] = check_acp(s, levels, start, stop)
    s["acp_graph"] = (not s.get("acp") and not s.get("obw")
                      and detect_acp_graph(s, data, levels, start, stop))
    ndiv = s["ndiv"]

    now = time.strftime("%Y-%m-%d %H:%M:%S")
    if write_csv:
        with open(base + ".csv", "w", newline="") as f:
            f.write(f"# {SCRIPT} {__version__}, {s.get('model_label', '?')} "
                    f"({s.get('how', '?')}), {s.get('captured', now)}\n")
            # everything read from the analyzer, so --from-csv can redraw it
            f.write("# settings: " + json.dumps(s, default=str, separators=(",", ":")) + "\n")
            w = csv.writer(f)
            hdr = ["freq_Hz"]
            for t in data:
                hdr += [f"{t}_level", f"{t}_raw"]    # level in s["unit"]
            w.writerow(hdr)
            for i, fr in enumerate(freqs):
                row = [f"{fr:.1f}"]
                for t in data:
                    row += [f"{levels[t][i]:.2f}", data[t][i]]
                w.writerow(row)

    fg, grid, bg = th["fg"], th["grid"], th["bg"]
    bottom = ref - ndiv * dbdiv
    peaks = s.get("peaklist")
    # Peak list: like the analyzer, half-height graticule at double dB/div
    # (5 x 20 dB instead of 10 x 10 dB) with the list underneath.
    # 0.9.42: model on the "Advantest" line, so the header is 0.18 in lower
    AX_TOP, AX_H = 0.905, (3.3 if peaks else 5.215)
    rows = min(len(peaks), 10) if peaks else 0
    H = AX_TOP + AX_H + 0.95 + 0.52 + 0.21 * rows + 0.35 if peaks else 6.82
    yf = lambda d: 1 - d / H                     # inches from top -> fraction
    if peaks and ndiv % 2 == 0:
        ndiv, dbdiv = ndiv // 2, dbdiv * 2
    fig, ax = plt.subplots(figsize=(10, H), facecolor=bg)
    ax.set_facecolor(bg)
    for t in data:   # A (live trace) drawn on top of B
        ax.plot(range(n), levels[t], color=COLOURS[t], lw=0.9,
                zorder=3 if t == "A" else 2,
                )
    ax.set_xlim(0, n - 1)
    ax.set_ylim(bottom, ref)
    if s.get("window"):      # U3641 measurement window, shaded as on screen
        a, b = s["window"]
        xa = (a - start) / (stop - start) * (n - 1)
        xb = (b - start) / (stop - start) * (n - 1)
        ax.axvspan(max(xa, 0), min(xb, n - 1), color=th["window"], alpha=th["window_alpha"],
                   zorder=1, lw=0)
    if s.get("dline") is not None and bottom <= s["dline"] <= ref:
        ax.axhline(s["dline"], color=th["dline"], ls=(0, (2, 2)), lw=1.0, zorder=2)
        if not s.get("power"):   # level of the display line, as the analyzer shows it
            ax.text(8, s["dline"] + 0.15 * dbdiv, f"{s['dline']:.1f} {unit}",
                    ha="left", va="bottom", color=th["dline"], family="monospace",
                    fontsize=10, zorder=5)
        if s.get("power"):   # the result in the level unit (the screen shows only /Hz)
            ax.text(8, s["power"][0] + 0.15 * dbdiv,
                    f"{s['power'][2]} {s['power'][0]:.2f} {unit}", ha="left", va="bottom",
                    color=th["dline"], family="monospace", fontsize=10, zorder=5)
    ax.set_xticks([i * (n - 1) / 10 for i in range(11)])
    ax.set_yticks([ref - i * dbdiv for i in range(ndiv + 1)])
    ax.grid(color=grid, ls=":", lw=0.8)
    ax.tick_params(colors=bg, length=0)
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    for sp in ax.spines.values():
        sp.set_color(fg)

    mono = dict(color=fg, family="monospace", fontsize=11)
    left_y = [0.0]     # top-left text blocks in the graticule, stacked downwards

    def left_text(txt, transform=None, va="top", **kw):
        ax.annotate(txt, xy=(0.015, 0.95), xycoords="axes fraction",
                    xytext=(0, -left_y[0]), textcoords="offset points", va=va, **kw)
        left_y[0] += (txt.count("\n") + 1) * kw.get("fontsize", 11) * 1.25 + 6

    # level and frequency offset, labelled as on each screen (photos, 14 Dec
    # 2026). U3641: "REF OFS" then "FOFS 100.000 MHz". R3261/R3361: the
    # left column shows "FREQ OFS 100.0000 MHz" then "REF OFST" ("REF OFFSET"
    # at the top is only the data-entry area, like "DSPL LINE").
    u36 = s.get("model") == "U3641"
    offs = []
    if s.get("refofs") is not None:
        offs.append(("REF OFS" if u36 else "REF OFST", f"{s['refofs']:.1f} dB"))
    if s.get("frofs") is not None:
        f6 = s["frofs"] / 1e6
        # R3261/R3361 FREQ OFS: in MHz with the marker's resolution
        # (-50.000 MHz at 1.029 MHz span, 100.0000 MHz at 500 kHz)
        if u36:
            offs.append(("FOFS", f"{f6:.3f} MHz"))
        else:
            import math
            res = 10 ** math.floor(math.log10(s["span"] / 1000)) if s.get("span") else 1e3
            dec = max(0, round(math.log10(1e6 / res)))
            offs.append(("FREQ OFS", f"{f6:.{dec}f} MHz"))
    if not u36:
        offs.reverse()                   # R3261: FREQ OFS above REF OFST
    for lab, val in offs:
        left_text(f"{lab}\n {val}", **{**mono, "fontsize": 10})
    # "Advantest R3261" on one line, as on the front panel; --no-brand: model only
    x_model = GRID_L
    if brand:
        bt = fig.text(GRID_L, yf(0.245), "Advantest", color=th["brand"], family="sans-serif",
                      fontsize=15, fontweight="bold")
        x_model += (bt.get_window_extent(fig.canvas.get_renderer()).width
                    / fig.bbox.width + 0.008)
    if s.get("model_label"):
        fig.text(x_model, yf(0.245), s["model_label"], color=th["brand"] if brand else fg,
                 family="sans-serif", fontsize=13.5)   # 10 % below "Advantest"
    fig.text(GRID_L, yf(0.555), f"REF {ref:.1f} {unit}", **mono)
    fig.text(GRID_L, yf(0.765), f"{dbdiv:g} dB/", **mono)
    if s.get("att") is not None:
        fig.text(0.36, yf(0.555), f"ATT {s['att']:.0f} dB", **mono)
    if title:
        fig.text(0.36, yf(0.765), title, **mono)
    ax_bot = AX_TOP + AX_H
    # both frequency pairs: the R3261 shows START/STOP or CENTER/SPAN depending
    # on the last key pressed, which can't be queried, so the dump shows both:
    # START / STOP under the graticule edges, CENTER + SPAN in the middle
    fy = yf(ax_bot + 0.42)
    fig.text(GRID_L, fy, f"START {fmt_freq_full(s['start'])}", **mono)
    fig.text((GRID_L + GRID_R) / 2, fy, f"CENTER {fmt_freq_full(s['cf'])}   "
             f"SPAN {fmt_freq_full(s['span'])}", ha="center", **mono)
    fig.text(GRID_R, fy, f"STOP {fmt_freq_full(s['stop'])}", ha="right", **mono)
    if any(s.get(k) is not None for k in ("rbw", "vbw", "swp")):   # unknown in old CSVs
        fig.text(GRID_L, yf(ax_bot + 0.63),
                 f"RBW {fmt_freq(s.get('rbw'))}   VBW {fmt_freq(s.get('vbw'))}   "
                 f"SWP {fmt_time(s.get('swp'))}", **{**mono, "fontsize": 9})
    # status of the plotted traces, top right, like the analyzer's "A_write"
    renderer = fig.canvas.get_renderer()
    x = GRID_R                       # right-aligned against the grid's right edge
    for t in "BA":
        if t not in data:            # blank (not plotted) traces are not listed
            continue
        mode = s.get("modes", {}).get(t)
        txt = fig.text(x, yf(0.555), f"{t}_{mode}" if mode else t, ha="right",
                       **{**mono, "color": COLOURS[t]})
        x -= txt.get_window_extent(renderer).width / fig.bbox.width + 0.02

    if s.get("marker") and None not in s["marker"][:2] and stop > start:
        mf, ml, mode = s["marker"]
        t = list(data)[0]
        acp = s.get("acp")
        if acp:   # ACP is measured on trace A; GRAPH mode puts the channel
            # power in trace B (VIEW) and the analyzer's markers sit on B
            t = "A" if "A" in data else t
            if "B" in data and s["modes"].get("B") == "view":
                t = "B"
        if start <= mf <= stop and not acp:
            i = round((mf - start) / (stop - start) * (n - 1))
            # the marker belongs to the trace whose level matches the readout
            if mode == 1:
                # REL (display line on): the readout is relative to the line,
                # so the marker sits at readout + display line on the trace
                lm = ml + s["dline"] if s.get("mrel") and s.get("dline") is not None else ml
                t = min(data, key=lambda k: abs(levels[k][near_marker(levels[k], i, lm)] - lm))
                i = near_marker(levels[t], i, lm)
            # clip_on=False: a peak on the top line keeps a whole diamond,
            # sticking out above the graticule like the analyser's marker dot
            ax.plot(i, levels[t][i], marker="D", color=COLOURS[t], ms=7,
                    mfc="none", mew=1.5, zorder=4, clip_on=False)
        obw = s.get("obw")
        if s.get("acp_graph"):
            # as on the screen: reference (x) on the top line at CF (0 dB =
            # total power), delta marker (dot) on B; "MKR delta" + the channel
            # offset top left, the usual delta readout top right
            cb = COLOURS["B"]
            ax.plot((s["cf"] - start) / (stop - start) * (n - 1), ref, marker="x",
                    color=cb, ms=9, mew=1.8, zorder=4, clip_on=False)
            j = round((s["cf"] + mf - start) / (stop - start) * (n - 1))
            ax.plot(j, levels["B"][j], marker="o", color=cb, ms=6, zorder=4)
            left_text(f"ACP GRAPH\nMKR \u0394 {fmt_freq(mf)}",
                    transform=ax.transAxes, va="top", **{**mono, "fontsize": 10})
            ax.text(0.70, 0.95, f"dMKR B\n{fmt_freq7(mf)}\n{ml:.2f} dB",
                    transform=ax.transAxes, va="top", **{**mono, "color": cb})
        elif acp:
            up, low, chsp, bw = acp
            cf = s["cf"]
            # as on the analyzer: markers on the upper (x) and lower (dot)
            # adjacent channel frequencies, CF +- CH SPACE. The marker
            # readout is a delta between them (MF = -2 x CH SPACE).
            for fe, mk, ms in ((cf + chsp, "x", 9), (cf - chsp, "o", 6)):
                if start <= fe <= stop:
                    j = round((fe - start) / (stop - start) * (n - 1))
                    ax.plot(j, levels[t][j], marker=mk, color=COLOURS[t], ms=ms,
                            mew=1.8, zorder=4)
            ca = COLOURS["A" if "A" in data else t]   # ACP is measured on A
            ax.text(0.70, 0.95, f"ACPUP : {up:.2f} dB\nLOW   : {low:.2f} dB",
                    transform=ax.transAxes, va="top", **{**mono, "color": ca})
            lab = f"ACP CH SPACE {fmt_freq(chsp)}"   # BS is not shown on screen
            left_text(lab, transform=ax.transAxes, va="top",
                    **{**mono, "fontsize": 10})
        elif obw and fc_none(obw):
            # R3261/R3361: OBW? gives only the bandwidth. The rate (99 % by
            # default, settable on the panel) can't be queried, so it is not
            # shown. As on its screen: "OBW" + width top left, the delta marker
            # readout top right, reference marker (x) on the lower band edge,
            # delta marker on the upper edge, MF apart. The band's position is
            # taken from the trace (equal power tails giving width ~ OBW).
            _, bw, _ = obw
            mid = obw_centre(levels[t], start, stop, bw)
            if mid is not None:
                for fe, mk, ms in ((mid - abs(mf) / 2, "x", 9), (mid + abs(mf) / 2, "D", 7)):
                    if start <= fe <= stop:
                        j = round((fe - start) / (stop - start) * (n - 1))
                        ax.plot(j, levels[t][j], marker=mk, color=COLOURS[t], ms=ms,
                                mfc="none", mew=1.5, zorder=4)
            left_text(f"OBW\n{fmt_freq(bw)}",
                    transform=ax.transAxes, va="top", **{**mono, "color": COLOURS[t]})
            ax.text(0.70, 0.95, f"dMKR {t}\n{fmt_freq7(abs(mf))}\n{ml:.2f} dB",
                    transform=ax.transAxes, va="top", **{**mono, "color": COLOURS[t]})
        elif obw:
            # U3641: OBW? gives percentage, OBW and Fc
            pct, bw, fc = obw
            for fe in (fc - bw / 2, fc + bw / 2):
                if start <= fe <= stop:
                    j = round((fe - start) / (stop - start) * (n - 1))
                    ax.plot(j, levels[t][j], marker="D", color=COLOURS[t], ms=7,
                            mfc="none", mew=1.5, zorder=4)
            lines = [f"OBW {pct:.1f} %" if pct else "OBW", fmt_freq7(bw), f"Fc {fmt_freq7(fc)}"]
            ax.text(0.70, 0.95, "\n".join(lines), transform=ax.transAxes,
                    va="top", **{**mono, "color": COLOURS[t]})
        elif mode == 2 and s.get("xdb") is not None:
            # X dB down (REL): delta marker spans the band at the X dB points
            xp = xdb_points(levels[t], start, stop, abs(mf))
            if xp:
                for fe in xp[:2]:
                    x_ = (fe - start) / (stop - start) * (n - 1)
                    ax.plot(x_, xp[2], marker="D", color=COLOURS[t], ms=7,
                            mfc="none", mew=1.5, zorder=4)
            xv = s["xdb"]
            ax.text(0.70, 0.95, f"X dB DOWN {-abs(xv):.1f} dB\ndMKR {t}\n"
                    f"{fmt_freq7(abs(mf))}\n{ml:.2f} dB",
                    transform=ax.transAxes, va="top", **{**mono, "color": COLOURS[t]})
        elif mode == 2 and s.get("mlist"):
            # R3272: reference marker (triangle) at its absolute frequency,
            # multi-markers numbered, list under the readout, as on its screen
            ml_ = s["mlist"]
            f0, l0 = ml_["ref"]

            def put(fe, le, tt=None):
                # all markers sit on the reference marker's trace
                if not start <= fe <= stop:
                    return None
                i = round((fe - start) / (stop - start) * (n - 1))
                tt = tt or min(data, key=lambda k: abs(levels[k][near_marker(levels[k], i, le)]
                                                       - le))
                i = near_marker(levels[tt], i, le)
                return tt, i, levels[tt][i]

            hit = put(f0, l0)
            if hit:
                t = hit[0]
                ax.plot(hit[1], hit[2], marker="v", color=COLOURS[t], ms=9,
                        zorder=4, clip_on=False)
            marks = ml_["marks"] if ml_["multi"] else [(None, mf, ml)]
            for no, df, dl in marks:
                h = put(f0 + df, l0 + dl, hit[0] if hit else None)
                if h:
                    ax.plot(h[1], h[2], marker="D", color=COLOURS[h[0]], ms=6,
                            mfc="none", mew=1.5, zorder=4, clip_on=False)
                    if no is not None:
                        ax.annotate(str(no), (h[1], h[2]), xytext=(-9 if df < 0 else 4, 6),
                                    textcoords="offset points",
                                    **{**mono, "fontsize": 9, "color": COLOURS[h[0]]})
            txt = f"dMKR {t}\n{fmt_freq(mf)}\n{ml:.2f} dB"
            if ml_["multi"] and ml_["marks"]:
                txt += "\n\n" + "\n".join(f"MK{no}: {fmt_freq(df):>8} {dl:7.2f} dB"
                                            for no, df, dl in ml_["marks"])
            ax.text(0.70, 0.95, txt, transform=ax.transAxes, va="top",
                    **{**mono, "color": COLOURS[t]})
        else:
            tag = "dMKR" if mode == 2 else ("CNT" if s.get("counter") else "MKR")
            mu = "dB" if mode == 2 or s.get("mrel") else unit   # REL: re. display line
            if s.get("noise") in NOISE_UNIT:    # noise marker: density readout
                mu = NOISE_UNIT[s["noise"]]
            # marker frequency with the screen's resolution: span / 1000, down
            # to a decade (R3361: 3.499989 GHz at 2 MHz, 30.000 MHz at 1.029
            # MHz; R3261: 29.9986 MHz at 500 kHz; U3641: 125.009 MHz at 2 MHz,
            # 124.99 at 10 MHz, 125.6 at 100 MHz, and at most 100 kHz steps:
            # 123.4 MHz at 3.2 GHz span; R3261 at 3.6 GHz: 133.7 MHz, 1.0080 GHz)
            coarsest = 1e5
            mtxt = (fmt_peak_freq(mf, s.get("span"), coarsest) if tag == "MKR"
                    and s.get("model") in ("R3261", "R3361", "U3641")
                    else fmt_freq(mf) if tag == "dMKR" and s.get("model") == "R3272"
                    else fmt_freq7(mf))
            ax.text(0.70, 0.95, f"{tag} {t}\n{mtxt}\n{ml:.2f} {mu}",
                    transform=ax.transAxes, va="top", **{**mono, "color": COLOURS[t]})

    if s.get("power"):
        avg = s["power"][1]
        left_text("POWER AVG" + (f"\n # {avg}" if avg else ""),
                transform=ax.transAxes, va="top", **{**mono, "fontsize": 10})
    # date/time top right, on the baseline of "Advantest"
    fig.text(GRID_R, yf(0.245), s.get("captured", now)[:16], ha="right",
             **{**mono, "color": grid})
    foot = f"V {__version__}" + (f"  ·  {callsign}" if callsign else "")
    fig.text(GRID_R, 0.005, foot, ha="right", color=grid, family="monospace", fontsize=8)
    if peaks:
        draw_peaklist(fig, ax, peaks, yf, ax_bot + 0.95, mono, fg, grid,
                      COLOURS[list(data)[0]], start, stop, n, hilite=th["hilite"], unit=unit,
                      lv=
                      levels[list(data)[0]])
    fig.subplots_adjust(left=GRID_L, right=GRID_R, top=yf(AX_TOP), bottom=yf(ax_bot))
    meta = {
        "Software": f"{SCRIPT} {__version__}",
        "Title": title or f"{s.get('model_label', '')} screen dump",
        "Description": (f"model={s.get('model')} ({s.get('how', '?')}); "
                        f"cf={s.get('cf')} span={s.get('span')} ref={s.get('ref')} "
                        f"dbdiv={s.get('dbdiv')} ndiv={s.get('ndiv')} dv={s.get('dv')} "
                        f"tp={s.get('tp')} tpf={s.get('tpf')} modes={s.get('modes')} "
                        f"marker={s.get('marker')} counter={s.get('counter')} obw={s.get('obw')} "
                        f"peaklist={s.get('peaklist')} xdb={s.get('xdb')} acp={s.get('acp')} "
                        f"noise={s.get('noise')} window={s.get('window')} dline={s.get('dline')} "
                        f"power={s.get('power')}"),
        "Creation Time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if fmt == "pdf":
        # text stays text (embedded TrueType), so it is sharp and copyable
        from datetime import datetime
        meta = {"Title": meta["Title"], "Creator": meta["Software"],
                "Subject": meta["Description"], "CreationDate": datetime.now()}
        with matplotlib.rc_context({"pdf.fonttype": 42}):
            fig.savefig(base + ".pdf", facecolor=bg, metadata=meta)
    else:
        fig.savefig(base + ".png", dpi=150, facecolor=bg, metadata=meta)
    plt.close(fig)


# ---------------------------------------------------------------- redraw from CSV

def _old_csv_settings(model, freqs, data, levels):
    """CSVs written before 0.9.30 hold no settings. Rebuild what the trace
    columns allow: span from the frequencies, and REF and dB/div from the
    raw value -> dBm relation (dBm = ref - (full - raw) * k). Marker,
    RBW/VBW/SWP, ATT, trace modes and measurement results were never
    recorded and stay empty."""
    t = next(iter(data))
    xs, ys = data[t], levels[t]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0
    s = {"model": model, "start": freqs[0], "stop": freqs[-1],
         "cf": (freqs[0] + freqs[-1]) / 2, "span": freqs[-1] - freqs[0],
         "tpf": model == "U3641" and max(max(v) for v in data.values()) > 340,
         "modes": {}, "marker": None, "att": None, "rbw": None, "vbw": None,
         "swp": None}
    m = MODELS[model]
    full, bot = m["full"](s), m.get("bot", 0)
    best = None
    for dbdiv in (10.0, 5.0, 2.0, 1.0):     # which scale fits the slope best?
        for dv in (0, 1, None):
            s.update(dbdiv=dbdiv, dv=dv)
            ndiv = m["ndiv"](s)
            err = abs(dbdiv * ndiv / (full - bot) - k)
            if best is None or err < best[0]:
                best = (err, dbdiv, dv, ndiv)
    _, s["dbdiv"], s["dv"], s["ndiv"] = best
    s["ref"] = round(my + (full - mx) * k, 1) + 0.0   # no "-0.0"
    return s


def load_csv(path):
    """Read a CSV written with --csv: header line, settings line (0.9.30+),
    column names, then freq_Hz, <t>_level (before 0.9.36 <t>_dBm), <t>_raw
    per point. Returns
    (s, data, reduced) - reduced is True for an old CSV without settings."""
    head, settings = "", None
    with open(path, newline="") as f:
        lines = f.read().splitlines()
    rows = []
    for ln in lines:
        if ln.startswith("# settings: "):
            settings = json.loads(ln[len("# settings: "):])
        elif ln.startswith("#"):
            head = head or ln
        elif ln.strip():
            rows.append(ln)
    rd = list(csv.reader(rows))
    cols, body = rd[0], rd[1:]
    if "raw" in cols and "level_dBm" in cols:          # very first versions
        cols = ["freq_Hz" if c == "freq_Hz" else "A_raw" if c == "raw" else "A_dBm"
                for c in cols]
    traces = [c[:-4] for c in cols if c.endswith("_raw")]
    if not traces or not body:
        sys.exit(f"{path}: no trace data found")
    freqs = [float(r[0]) for r in body]
    data = {t: [int(float(r[cols.index(t + "_raw")])) for r in body] for t in traces}
    lc = lambda t: cols.index(t + "_level") if t + "_level" in cols else cols.index(t + "_dBm")
    levels = {t: [float(r[lc(t)]) for r in body] for t in traces}
    if settings:
        return settings, data, False
    # old CSV: "# advantest_screen_dump.py 0.9.26, R3272 (how), 2026-12-11 16:21:18"
    m = re.match(r"#\s*\S+\s+\S+,\s*(.+?)\s*\((.*)\),\s*(.+)$", head)
    label, how, when = (m.group(1), m.group(2), m.group(3)) if m else ("R3261", "?", None)
    model = next((x for x in MODELS if x in label), "R3261")
    s = _old_csv_settings(model, freqs, data, levels)
    s.update(model_label=label, how=how)
    if when:
        s["captured"] = when
    return s, data, True



def main():
    p = argparse.ArgumentParser(
        description=f"Advantest R3261/R3361/U3641/R3272 screen capture over GPIB ({__version__})")
    p.add_argument("--version", action="version", version=f"{SCRIPT} {__version__}")
    p.add_argument("address", type=int, nargs="?",
                   help="analyzer GPIB address (not needed with --from-csv)")
    p.add_argument("--from-csv", metavar="FILE",
                   help="no GPIB: redraw a capture from a CSV written with --csv")
    p.add_argument("-r", "--resource", default=None,
                   help="full VISA resource name instead of GPIB0::<address>::INSTR "
                        "(other board, other adapter)")
    p.add_argument("--backend", default="",
                   help='pyvisa backend, e.g. "@py" for pyvisa-py (needed for Prologix/AR488)')
    p.add_argument("-t", "--traces", default="auto",
                   help="A, B, AB or auto (= every trace not set to BLANK)")
    p.add_argument("-s", "--single", action="store_true",
                   help="take one single sweep before reading, then restore trigger mode")
    p.add_argument("-o", "--out", default=None, help="output base name (no extension)")
    p.add_argument("--title", default=None, help="text line shown under ATT")
    p.add_argument("-m", "--model", type=str.upper, choices=sorted(MODELS),
                   help="analyzer model; default: detect it (R3261 and R3361 show as R3261 / R3361)")
    p.add_argument("--csv", action="store_true",
                   help="also write a CSV of frequency/level per trace")
    p.add_argument("--call", default=CALLSIGN, metavar="TEXT",
                   help=f"text in the bottom right corner (default {CALLSIGN!r}, '' = none)")
    p.add_argument("--no-brand", action="store_true",
                   help="leave out the red 'Advantest' text top left")
    p.add_argument("--light", action="store_true",
                   help="light background (for printing); default is the dark screen look")
    p.add_argument("--format", choices=FORMATS, default="png",
                   help="output file type: png (default) or pdf")
    p.add_argument("--keep-blank", action="store_true",
                   help="also plot traces that are set to BLANK")
    p.add_argument("--repeat", type=int, metavar="N", default=None,
                   help="take N captures (0 = until Ctrl-C)")
    p.add_argument("--interval", metavar="T", default=None,
                   help="time from the start of one capture to the next, with "
                        "a unit: e.g. 30s or 5m (only with --repeat)")
    a = p.parse_args()

    if a.from_csv:
        if a.csv:
            sys.exit("--csv cannot be combined with --from-csv")
        if a.repeat is not None or a.interval is not None:
            sys.exit("--repeat/--interval cannot be combined with --from-csv")
        s, data, reduced = load_csv(a.from_csv)
        if a.model:
            s["model"] = s["model_label"] = a.model
        s.setdefault("ndiv", MODELS[s["model"]]["ndiv"](s))
        base = a.out or re.sub(r"\.csv$", "", a.from_csv, flags=re.I)
        render(s, data, base, a.title, not a.no_brand, False, a.call,
               "light" if a.light else "dark", a.format)
        note = ("  (old CSV without settings: marker, RBW/VBW/SWP, ATT, trace modes "
                "and measurement results were not recorded)") if reduced else ""
        print(f"{SCRIPT} {__version__}: redrew {a.from_csv} as {base}.{a.format} "
              f"(traces {''.join(data)}, {s['model']}){note}")
        return
    if a.address is None:
        p.error("the GPIB address is required (or use --from-csv FILE)")

    traces = a.traces.upper()
    if traces != "AUTO" and not set(traces) <= {"A", "B"}:
        sys.exit("--traces must be A, B, AB or auto")
    interval = parse_interval(a.interval) if a.interval is not None else 0.0
    if a.repeat is None:
        if a.interval is not None:
            sys.exit("--interval needs --repeat N")
        capture(a, traces, a.out)
        return
    if a.repeat < 0:
        sys.exit("--repeat must be 0 (until Ctrl-C) or more")
    repeat_captures(a, traces, a.repeat, interval)


def parse_interval(text):
    """'30s' or '5m' (also '1.5m') -> seconds. A bare number is refused, so a
    typo can't silently turn minutes into seconds."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([sm])\s*", text or "", flags=re.I)
    if not m:
        sys.exit(f"--interval {text!r}: give a number with a unit, e.g. 30s or 5m")
    return float(m.group(1)) * (60 if m.group(2).lower() == "m" else 1)


def capture(a, traces, out):
    """One capture: read the analyser, write the PNG/PDF (and CSV)."""
    known = a.model
    s, data = acquire(a.address, "auto" if traces == "AUTO" else traces,
                      a.single, a.keep_blank, known, a.resource, a.backend)
    s["model"], how = choose_model(s, data, a.address, a.model)
    s["how"] = how
    s["ndiv"] = MODELS[s["model"]]["ndiv"](s)
    # R3261 and R3361 share the same scale; without TYP? they can't be told apart
    if how != "given":
        s["model_label"] = "R3261 / R3361" if s["model"] in ("R3261", "R3361") else s["model"]
    else:
        s["model_label"] = s["model"]
    if s["model"] in ("U3641", "R3261", "R3361") and s.get("typename"):
        s["model_label"] = s["typename"]          # e.g. U4941, U4341N, R3361B
    # default file name starts with the model, e.g. U3641_20261208_144012.png
    s["captured"] = time.strftime("%Y-%m-%d %H:%M:%S")
    name = s["model_label"] if s.get("typename") else s["model"]
    base = out or time.strftime(f"{name}_%Y%m%d_%H%M%S")
    render(s, data, base, a.title, not a.no_brand, a.csv, a.call,
           "light" if a.light else "dark", a.format)
    saved = f"{base}.{a.format}" + (f" and {base}.csv" if a.csv else "")
    print(f"{SCRIPT} {__version__}: saved {saved}  (traces {''.join(data)}, {s['model_label'] + ' (U3641 family)' if s['model'] == 'U3641' and s['model_label'] != 'U3641' else s['model_label']} - {how})")


def repeat_captures(a, traces, n, interval):
    """N captures (0 = endless), started every `interval` seconds. Ctrl-C
    doesn't break off a capture: the one in progress is finished and saved
    (the analyser is returned to local after every capture), then it stops.
    With -o NAME the files are NAME_0001, NAME_0002, ...; without -o each
    file gets its own time stamp as usual."""
    import signal
    stop = {"now": False}

    def on_ctrl_c(signum, frame):
        if not stop["now"]:
            print("\n^C: finishing the current capture, then stopping")
        stop["now"] = True

    old = signal.signal(signal.SIGINT, on_ctrl_c)
    total = "Capturing until ^C" if n == 0 else f"{n} captures"
    print(total + (f", every {interval:g} s" if interval else ", back to back")
          + ("  -  ^C to terminate acquisition" if n == 0 else ""))
    done = 0
    slow_warned = False
    last_stamp = None
    try:
        while not stop["now"] and (n == 0 or done < n):
            t0 = time.monotonic()
            done += 1
            out = f"{a.out}_{done:04d}" if a.out else None
            # time-stamped names have 1 s resolution: never reuse one
            while not a.out and time.strftime("%Y%m%d_%H%M%S") == last_stamp:
                time.sleep(0.05)
            last_stamp = time.strftime("%Y%m%d_%H%M%S")
            capture(a, traces, out)
            if stop["now"] or (n and done >= n):
                break
            wait = interval - (time.monotonic() - t0)
            if wait < 0 and interval and not slow_warned:
                print(f"note: a capture takes longer than the interval ({interval:g} s); "
                      "the next one starts right away")
                slow_warned = True
            end = time.monotonic() + max(wait, 0)
            while not stop["now"] and time.monotonic() < end:   # short steps: ^C stays quick
                time.sleep(min(0.2, end - time.monotonic()) if end > time.monotonic() else 0)
    finally:
        signal.signal(signal.SIGINT, old)
    print(f"{done} capture{'s' if done != 1 else ''} saved")


if __name__ == "__main__":
    main()

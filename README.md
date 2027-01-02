# Advantest spectrum analyser screen dumps

`advantest_screen_dump.py` rebuilds the screen of an Advantest spectrum
analyser as a PNG (and optionally a CSV) from ordinary GPIB queries. It does
not use the analyser's plotter output, so it works with a controller-side
adapter such as the Keysight 82357B. In general, any GPIB adapter that is
properly installed and supported by pyvisa will work (Keysight, NI or another
VISA library, or pyvisa-py); the binary trace read needs EOI, and `--single`
needs serial poll. Only the Keysight 82357B has been tested.

If you would rather have the analyser's own pen-plotter output (HP-GL), there
is a separate script for that: `advantest_plt.py`, see
[Companion scripts](#companion-scripts). The screen dump is the recommended
one: it shows information the analyser leaves out of its plot, such as the
OBW and ACP results, and it gives a more polished picture.

Current version: **0.9.52**

Currently supported Advantest spectrum analysers: R3261A and B, R3361A and B,
U3641, and R3272 (early support). The U4941/U4341/U4342 series should work as
well (same command set and screen as the U3641, untested).

| Model | Status |
|-------|--------|
| R3261A / R3261B | supported (all scales, marker, counter, OBW, display line) |
| R3361A / R3361B | supported (same command set and scale as the R3261; tested on an R3361A modded to B, incl. above 3 GHz) |
| U3641 | supported (all scales and measurement functions, incl. ACP POINT and GRAPH) |
| U4941 / U4341 / U4342 | expected to work, untested: same GPIB commands, trace format and screen as the U3641 (manual 11.9); the TYPE? name is used for the label and file name |
| R3272 | early support: traces A/B, marker, scale; delta and multi-markers (tested by Jan PA0JMY) |

The model is recognised automatically, at any GPIB address. The R3261 and
R3361 give their exact model, such as "R3361B", with the `TYP?` query (tested
on firmware E20). One that doesn't answer it is labelled "R3261 / R3361",
unless you give `-m R3261` or `-m R3361`.

## Non-SCPI instruments

These analysers predate SCPI and use Advantest's own GPIB command set: there is
no `*IDN?`, and the queries, answer formats and trace scale differ per model.
The script therefore has to be tailored to each instrument, and only the models
above are known to work. If you own an Advantest analyser of the same era,
please test the script and report your findings (see the HowTo), so that support
for your model can be added.

## Quick start

```
pip install pyvisa matplotlib
python advantest_screen_dump.py 27           # GPIB address 27
python advantest_screen_dump.py 27 --csv     # also write the trace data and settings
python advantest_screen_dump.py --from-csv U3641_20261208_144012.csv   # redraw, no GPIB
python advantest_screen_dump.py 27 --light --format pdf   # light background, PDF for print
```

From 0.9.30 the CSV holds the trace data and every setting read from the analyser,
so `--from-csv` can redraw a capture later with the current drawing code. CSVs
from older versions contain only the traces and are redrawn without marker,
RBW/VBW/SWP, ATT, trace modes and measurement results.

For signals that change from sweep to sweep (modulation, noise), capture with
`--single` so the trace and the readouts come from the same sweep.

Levels are shown in the unit set on the analyser (dBm, dBmV, dBµV, dBµV EMF,
dBpW on the R3261/R3361 and U3641); the linear units (V, W) and dB are refused
with a message. The R3272 is always labelled dBm. Reference level and
frequency offsets are shown top left in the graticule with the analyser's own
labels: "FREQ OFS" / "REF OFST" on the R3261/R3361, "REF OFS" / "FOFS" on the
U3641 (from 0.9.39).

The footer shows START and STOP as well as CENTER and SPAN (from 0.9.40). The
R3261/R3361 and U3641 show one pair or the other depending on the last key pressed, and
that cannot be read over GPIB.

Repeated captures (from 0.9.36):

```
python advantest_screen_dump.py 27 --repeat 10 --interval 30s -o drift   # drift_0001 ... drift_0010
python advantest_screen_dump.py 27 --repeat 0 --interval 5m              # until ^C
```

`--interval` takes a unit (`s` or `m`); without it the captures run back to
back. Ctrl-C finishes the capture in progress before stopping.

You also need a VISA library (Keysight IO Libraries or NI-VISA), or pyvisa-py.

## Companion scripts

Both use GPIB commands that are not in Advantest's manual. They need pyvisa; the
only argument is the GPIB address.

### advantest_plt.py: the analyser's own plot

```
python advantest_plt.py 27                          # writes PLT_27_<date>_<time>.plt and .png
python advantest_plt.py PLT_27_20261225_180847.plt  # redraw a saved plot, no GPIB
```

For those who prefer the analyser's own plot: this script fetches what the
analyser would send to a pen plotter (HP-GL, `PLT` command) and draws it as a
PNG. `advantest_screen_dump.py` remains the recommended script. The analyser
leaves things out of its plot that the screen dump does show, such as the OBW
and ACP results, and the screen dump looks more polished. Set the PLOT menu
(SHIFT, 8) to 8 pens to get separate colours. Needs Pillow, which comes with
matplotlib.

Tested with a Keysight 82357B on an R3261, firmware E02 (one trace) and E20 (one
and two traces), and on a U3641 (one and two traces). The U3641 sends no EOI at the end
of its plot, so the script first asks `TYPE?` and on a U-model stops at the plot's
closing line feed. The R3272 has no `PLT`, but documented plotter commands:
on an R3272 the script sets its plotter output to addressable mode (this stays
set on the analyser), sends `PLOT` and reads what comes back. That part is new
and not yet tested. Other models are untested.
While a plot is being sent the GPIB bus is busy, so other scripts on the same
adapter wait or time out: don't run them at the same time.

**Warning:** do not interrupt it while it reads. If the PC stops halfway, the
analyser waits forever and all its keys, PRESET included, are dead until it is
switched off and on.

### advantest_rom_dump.py: backup of the firmware

```
python advantest_rom_dump.py 27                     # writes ROM_<version>_27.bin
```

Copies the 512 KB of program EPROM with the read-only `$RM` command. It takes over
half an hour; Ctrl-C is safe, the next run continues. Tested on an R3261 with
E02 and E20 firmware. The R3272 and the U3641 don't read memory with `$RM`;
on an analyser that doesn't, the script says so and stops. Other models are
untested. The firmware belongs to Advantest and is not included here.

## Sample output

![U3641 channel power of a GPS L1 simulation](Sample%20output/U3641_channel_power_GPS_L1.png)

More captures from the U3641, R3261 and R3272, with a short description of
each, are in [`Sample output/`](Sample%20output/).

## Documentation

The HowTo for users/testers, in English, French and Dutch, is in [`docs/`](docs/):

- [advantest_screen_dump_HowTo.pdf](docs/advantest_screen_dump_HowTo.pdf)
- [advantest_screen_dump_HowTo_FR.pdf](docs/advantest_screen_dump_HowTo_FR.pdf)
- [advantest_screen_dump_HowTo_DU.pdf](docs/advantest_screen_dump_HowTo_DU.pdf)

It covers usage, the measurement functions, model detection, how to test,
what to report back, and what is still to be tested.

## Acknowledgements

Thanks to Jan PA0JMY for testing R3272 support.

The `PLT` command was found by ShadowStacker for
[EasyATE](https://github.com/ShadowStacker/Advantest-R3361A-EasyATE) (MIT License);
the HP-GL decoding in `advantest_plt.py` is based on it, and its licence text is in
that file. The `$RM` command was found by macafeeje (EEVblog and the groups.io
advantestinstrument group).

## Licence

BSD 2-Clause, see [LICENSE](LICENSE).

PA1WBU

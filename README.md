# Advantest spectrum analyser screen dumps

`advantest_screen_dump.py` rebuilds the screen of an Advantest spectrum
analyser as a PNG (and optionally a CSV) from ordinary GPIB queries. It does
not use the analyser's plotter output, so it works with a controller-side
adapter such as the Keysight 82357B. In general, any GPIB adapter that is
properly installed and supported by pyvisa will work (Keysight, NI or another
VISA library, or pyvisa-py); the binary trace read needs EOI, and `--single`
needs serial poll. Only the Keysight 82357B has been tested.

Current version: **0.9.45**

Currently supported Advantest spectrum analysers: R3261A and B, R3361A and B,
U3641, and R3272 (early support). The U4941/U4341/U4342 series should work as
well (same command set and screen as the U3641, untested).

| Model | Status |
|-------|--------|
| R3261A / R3261B | supported (all scales, marker, counter, OBW, display line) |
| R3361A / R3361B | supported (same command set and scale as the R3261; tested on an R3361A modded to B, incl. above 3 GHz) |
| U3641 | supported (all scales and measurement functions, incl. ACP POINT and GRAPH) |
| U4941 / U4341 / U4342 | expected to work, untested: same GPIB commands, trace format and screen as the U3641 (manual 11.9); the TYPE? name is used for the label and file name |
| R3272 | early support: traces A/B, marker, scale |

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

## Licence

BSD 2-Clause, see [LICENSE](LICENSE).

PA1WBU

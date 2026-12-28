# Sample output

Captures made with `advantest_screen_dump.py` on real analysers. The version
is shown bottom right in each PNG. The measurement-function samples below were
redrawn with `--from-csv` from the CSV next to them.

## Redraw a sample yourself

A CSV written with `--csv` holds the trace data and every setting read from
the analyser (REF, scale, RBW/VBW/SWP, markers, measurement results, offsets,
level unit). `--from-csv` draws the screen again from that file alone: no
analyser, no GPIB adapter and no pyvisa needed, only Python with matplotlib.
So you can try the script with the CSVs here before connecting anything, and
an old capture can be redrawn later with a newer version of the script.

```
pip install matplotlib
python advantest_screen_dump.py --from-csv U3641_OBW_FM.csv                  # U3641_OBW_FM.png
python advantest_screen_dump.py --from-csv U3641_OBW_FM.csv -o obw_copy      # other file name
python advantest_screen_dump.py --from-csv U3641_OBW_FM.csv --light --format pdf   # for print
python advantest_screen_dump.py --from-csv U3641_OBW_FM.csv --title "FM test, 25 kHz dev"
```

The usual drawing options (`-o`, `--title`, `--call`, `--no-brand`, `--light`,
`--format`) work the same as for a live capture. Without `-o` the picture gets
the CSV's name, so a PNG next to the CSV is overwritten. CSVs from versions
before 0.9.30 hold only the traces; they are redrawn without marker, settings
and measurement results.

## U3641

| File | What it shows |
|------|---------------|
| [U3641_channel_power_GPS_L1.png](U3641_channel_power_GPS_L1.png) | Channel power of a GPS L1 simulation from an Anritsu MG3700A (set to −30 dBm): shaded measurement window, “POWER AVG # 100”, readout in dBm/Hz and the result in dBm at the display line |
| [U3641_display_line_REL_marker.png](U3641_display_line_REL_marker.png) | Display line on, marker readout relative to it (REL, in dB) |
| [U3641_dBuV_display_line_REL_marker.png](U3641_dBuV_display_line_REL_marker.png) ([CSV](U3641_dBuV_display_line_REL_marker.csv)) | Level unit dBµV: REF 111.1 dBµV, display line at 61.1 dBµV, marker 45.33 dB REL on the 106.43 dBµV peak |
| [U3641_reference_level_offset.png](U3641_reference_level_offset.png) ([CSV](U3641_reference_level_offset.csv)) | Reference level offset 10 dB: REF 19.0 dBm and marker 9.29 dBm include the offset, “REF OFS 10.0 dB” top left as on the screen |
| [U3641_5dB_div.png](U3641_5dB_div.png) | 1 GHz carrier at 5 dB/div |
| [U3641_1dB_div.png](U3641_1dB_div.png) | The same carrier at 1 dB/div |
| [U3641_traces_A_B_write.png](U3641_traces_A_B_write.png) | Traces A and B both in WRITE (0–3.2 GHz); the seam where they start to differ is the sweep moving on between the two trace reads |

### Measurement functions (U3641)

Signal: HP 8642A at 30 MHz, FM with 1 kHz modulation and 25 kHz deviation.
Captured with `--single`; trace A in MAX HOLD except for the peak list.

| File | What it shows |
|------|---------------|
| [U3641_OBW_FM.png](U3641_OBW_FM.png) ([CSV](U3641_OBW_FM.csv)) | OBW 99 %: bandwidth and Fc, markers on the band edges |
| [U3641_ACP_POINT_FM.png](U3641_ACP_POINT_FM.png) ([CSV](U3641_ACP_POINT_FM.csv)) | ACP POINT, 25 kHz channel spacing: ACPUP / LOW, markers on CF ± CH SPACE |
| [U3641_ACP_GRAPH_FM.png](U3641_ACP_GRAPH_FM.png) ([CSV](U3641_ACP_GRAPH_FM.csv)) | ACP GRAPH: channel power (dB re. total) in trace B, delta marker on B at −26 kHz |
| [U3641_XdB_down_FM.png](U3641_XdB_down_FM.png) ([CSV](U3641_XdB_down_FM.csv)) | X dB down (3 dB): width and markers at the 3 dB points |
| [U3641_peak_list_FM.png](U3641_peak_list_FM.png) ([CSV](U3641_peak_list_FM.csv)) | Peak list (6): half-height graticule at 20 dB/div with the table, as on the screen; trace A in WRITE shows the FM sidebands |
| [U3641_peak_list_FM_100kHz_span.png](U3641_peak_list_FM_100kHz_span.png) ([CSV](U3641_peak_list_FM_100kHz_span.csv)) | Peak list (9) at 1 GHz, 100 kHz span, RBW 1 kHz, FM with 10 kHz modulation and 25 kHz deviation: the separate Bessel lines 10 kHz apart, carrier almost suppressed (index 2.5). At this span the frequencies have 100 Hz resolution, as on the screen |

## R3261

| File | What it shows |
|------|---------------|
| [R3261_1dB_div_display_line.png](R3261_1dB_div_display_line.png) | 30 MHz CAL signal at 1 dB/div, display line at −20 dBm, marker readout relative to it |
| [R3261_10dB_div_12_divisions.png](R3261_10dB_div_12_divisions.png) | 10 dB/div with the 12-division display (DV1) |
| [R3261_10dB_div_12_divisions_display_line.png](R3261_10dB_div_12_divisions_display_line.png) | The same with the display line at −75 dBm |
| [R3261_dBuV_display_line_REL_marker.png](R3261_dBuV_display_line_REL_marker.png) ([CSV](R3261_dBuV_display_line_REL_marker.csv)) | Level unit dBµV: REF 107.0 dBµV (= 0 dBm), display line at 67.0 dBµV, marker 20.12 dB REL on the 87.1 dBµV peak |
| [R3361B_level_and_frequency_offset.png](R3361B_level_and_frequency_offset.png) ([CSV](R3361B_level_and_frequency_offset.csv)) | R3361B, negative frequency offset −50 MHz and reference level offset 10 dB: the 30 MHz CAL signal reads −20.000 MHz, −10.05 dBm |
| [R3261_level_and_frequency_offset.png](R3261_level_and_frequency_offset.png) ([CSV](R3261_level_and_frequency_offset.csv)) | Frequency offset 100 MHz and reference level offset 10 dB: the 30 MHz CAL signal reads 129.9979 MHz, −9.95 dBm; “FREQ OFS” and “REF OFST” top left as on the screen |
| [R3261_OBW_CW.png](R3261_OBW_CW.png) ([CSV](R3261_OBW_CW.csv)) | OBW on a 30 MHz carrier: “OBW” and the bandwidth top left, delta marker readout top right (the R3261 rate cannot be read over GPIB) |
| [R3261_PLT_traces_A_B.png](R3261_PLT_traces_A_B.png) ([HP-GL](R3261_PLT_traces_A_B.plt)) | The analyser's own plot, fetched with `advantest_plt.py` (firmware E20, 8 pens): trace A (write), trace B (view), marker on B. B was stored at another reference level |
| [U3641_PLT_one_trace.png](U3641_PLT_one_trace.png) ([HP-GL](U3641_PLT_one_trace.plt)) | The U3641's own plot: one trace, CAL signal, REF 0 dBm. Pens: 1 grid, 2 text, 3 trace A. Its layout follows the U3641 screen (REF and ATT on one line, trace status top right) |
| [U3641_PLT_traces_A_B.png](U3641_PLT_traces_A_B.png) ([HP-GL](U3641_PLT_traces_A_B.plt)) | The U3641's own plot with two traces: A (view, pen 3), stored at REF 0 dBm, and B (write, pen 4) at REF −16.1 dBm. A view trace keeps its place on the screen, so A sits 16 dB lower than B |

## R3272

| File | What it shows |
|------|---------------|
| [R3272_traces_A_B.png](R3272_traces_A_B.png) | Traces A (write) and B (view), 1001 points, marker on the peak |
| [R3272_traces_A_B.csv](R3272_traces_A_B.csv) | The CSV written with `--csv` for the same capture |
| [R3272_delta_multi_marker.png](R3272_delta_multi_marker.png) ([CSV](R3272_delta_multi_marker.csv)) | Delta marker with multi-markers (Jan PA0JMY): reference marker on the B peak, MK1 and MK2 at ±25 kHz, and the MK list as on the R3272 screen |

R3272 captures courtesy of Jan PA0JMY.

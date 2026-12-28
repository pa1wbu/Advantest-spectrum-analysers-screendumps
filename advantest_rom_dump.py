#!/usr/bin/env python3
"""advantest_rom_dump.py - copy the firmware of an Advantest R3261/R3361 to a file, over GPIB.

  python advantest_rom_dump.py 27        analyzer at GPIB address 27

Reads the 512 KB of program EPROM with the $RM command (undocumented; found by macafeeje,
see EEVblog and the groups.io advantestinstrument group). It only reads: no command that
writes to the analyzer's memory is in this script. Every block is read twice and compared.

It takes a while and the keys are locked meanwhile. Ctrl-C is safe: start the same command
again and it continues where it was. Result: ROM_<version>_<address>.bin, the four EPROMs as
the processor sees them. Tested on an R3261 with firmware E02 and E20 (over half an hour).
The R3272 (answers '0') and the U3641 (answers '002f' for every address) don't read
memory with $RM; the script then says so and stops.
Other models are untested.
The firmware is Advantest's: use the copy as a backup for your own instrument.

Needs:  pip install pyvisa, plus a VISA library (Keysight IO Libraries, NI-VISA).
Copyright (c) 2026, Wilko Bulte, PA1WBU. BSD 2-Clause License.
"""
__version__ = "0.1.2"
__date__ = "2026-12-28"

import hashlib
import re
import sys
import time
from pathlib import Path

SIZE, BLOCK = 0x80000, 512


def read_long(sa, at):
    r = sa.query(f"$RMLH{at:X}").strip()
    if not re.fullmatch(r"[0-9A-Fa-f]{8}", r):
        raise ValueError(f"unexpected answer {r!r} for address {at:X}")
    return bytes.fromhex(r)


def read_block(sa, at):
    for _ in range(5):
        one, two = (b"".join(read_long(sa, a) for a in range(at, at + BLOCK, 4)) for _ in "12")
        if one == two:
            return one
    raise ValueError(f"block {at:X} keeps reading differently")


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit() or int(sys.argv[1]) > 30:
        sys.exit(f"advantest_rom_dump.py {__version__} ({__date__})\n"
                 "usage: python advantest_rom_dump.py 27      (GPIB address)")
    import pyvisa
    from pyvisa import constants as C

    addr = sys.argv[1]
    sa = pyvisa.ResourceManager().open_resource(f"GPIB0::{addr}::INSTR")
    sa.timeout = 5000
    sa.read_termination = sa.write_termination = "\n"
    try:
        sa.write("DL0")         # CR LF + EOI
        sa.write("HD0")         # headers off
        try:
            version = read_long(sa, 0x180000).decode("latin-1").strip()
        except (ValueError, pyvisa.errors.VisaIOError) as e:
            sa.write("S2")      # clear the syntax error
            sys.exit(f"this analyzer does not answer $RM ({e}), so its firmware can't be "
                     "read this way.\nadvantest_rom_dump.py works on the R3261/R3361 only")
        if not re.fullmatch(r"[A-Z]\d\d", version):
            print(f"note: no version text where it is expected (got {version!r})")
            version = "unknown"
        start = read_long(sa, 0) + read_long(sa, 4)
        stack, entry = int.from_bytes(start[:4], "big"), int.from_bytes(start[4:], "big")
        if not (0x100000 <= stack < 0x200000 and 8 <= entry < SIZE):
            sys.exit(f"this does not look like R3261/R3361 firmware: it begins with {start.hex()}")
        name = Path(f"ROM_{version}_{addr}")
        part, final = name.with_suffix(".part"), name.with_suffix(".bin")
        if final.exists():
            sys.exit(f"{final} is already there. Rename or remove it first")
        done = part.stat().st_size // BLOCK * BLOCK if part.exists() else 0
        if done:
            with open(part, "rb+") as f:
                if f.read(8) != start:
                    sys.exit(f"{part} is from another analyzer. Rename or remove it first")
                f.truncate(done)
        print(f"firmware {version}; " + (f"continuing at {done // 1024} of {SIZE // 1024} KB"
                                         if done else f"reading {SIZE // 1024} KB"))
        t0, first = time.monotonic(), done
        with open(part, "ab") as f:
            while done < SIZE:
                f.write(read_block(sa, done))
                f.flush()
                done += BLOCK
                left = (time.monotonic() - t0) / (done - first) * (SIZE - done)
                print(f"\r{done / SIZE:6.1%}   about {left / 60:4.1f} min left ", end="", flush=True)
        part.rename(final)
        data = final.read_bytes()
        found = re.search(rb"[A-Z]\d\d [A-Z][a-z]{2} \d\d \d\d:\d\d \d{4}", data)
        print(f"\nsaved {final}, {len(data)} bytes")
        print(f"version text in the ROM: {found[0].decode() if found else 'not found'}")
        print(f"sha256: {hashlib.sha256(data).hexdigest()}")
    except KeyboardInterrupt:
        print("\nstopped. Run the same command again to continue")
    except (ValueError, pyvisa.errors.VisaIOError) as e:
        sys.exit(f"\nstopped: {e}\nRun the same command again to continue")
    finally:
        for step in (lambda: sa.write("DL3"),       # back to the power-on delimiter
                     lambda: sa.control_ren(C.VI_GPIB_REN_ADDRESS_GTL)):    # front panel back
            try:
                step()
            except Exception:
                pass
        sa.close()


if __name__ == "__main__":
    main()

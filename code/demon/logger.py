"""
logger.py  -  PC side of relay_demon.ino

Usage
    pip install pyserial
    python logger.py          (finds the Arduino by itself)
    python logger.py COM5     (or name the port)

Type commands and press Enter:
    P3  P5  P7  NEXT  STOP  DEMON  BLIND  TAU 10  STATUS  EXIT

Output in relay_logs/<date_time>/
    raw_log.txt        every line received / command sent, with PC time
    PHASE5_TAU1.csv    one CSV per run (re-running a run makes ..._2.csv)
"""
import csv
import os
import sys
import threading
import time
from datetime import datetime

import serial
from serial.tools import list_ports

BAUD = 115200
ARDUINO_HINTS = ("arduino", "ch340", "ch341", "wch", "usb-serial", "usb serial")


def stamp():
    return datetime.now().isoformat(timespec="milliseconds")


def pick_port():
    if len(sys.argv) > 1:
        return sys.argv[1]
    ports = list(list_ports.comports())
    print("Serial ports found:")
    for p in ports:
        print(f"  {p.device}  {p.description}")
    hits = [p.device for p in ports
            if any(h in (p.description or "").lower() for h in ARDUINO_HINTS)]
    if len(hits) == 1:
        return hits[0]
    if len(ports) == 1:
        return ports[0].device
    return input("Which port is the Arduino (e.g. COM3)? ").strip()


class RunFiles:
    """One CSV per run. Columns come from the Arduino's HEADER line."""

    def __init__(self, folder):
        self.folder = folder
        self.columns = None
        self.f = None
        self.writer = None
        self.key = None
        self.need_new_file = True
        self._reset_stats()

    def _reset_stats(self):
        self.rows = self.fired = self.samples = self.high = 0
        self.dv_fired = []

    def set_header(self, columns):
        self.columns = columns

    def new_run(self):
        self.need_new_file = True

    def write(self, fields):
        key = (fields[0], fields[1])
        if self.need_new_file or key != self.key:
            self._open(key)
        self.writer.writerow([stamp()] + fields)
        self.f.flush()
        self._update_stats(fields)

    def _open(self, key):
        self.close()
        base = f"{key[0]}_{key[1]}"
        path = os.path.join(self.folder, base + ".csv")
        k = 2
        while os.path.exists(path):
            path = os.path.join(self.folder, f"{base}_{k}.csv")
            k += 1
        self.f = open(path, "w", newline="")
        self.writer = csv.writer(self.f)
        self.writer.writerow(["pc_time"] + self.columns)
        self.key = key
        self.need_new_file = False
        self._reset_stats()
        print(f"[logger] saving {key[0]} {key[1]} -> {path}")

    def _update_stats(self, fields):
        row = dict(zip(self.columns, fields))
        try:
            self.rows += 1
            self.samples += int(row["n_samples"])
            self.high += int(row["n_high"])
            if row["fired"] == "1":
                self.fired += 1
                self.dv_fired.append(float(row["v_after_V"]) - float(row["v_before_V"]))
        except (KeyError, ValueError):
            pass

    def summary(self):
        if not self.key or not self.rows:
            return
        p_high = self.high / self.samples if self.samples else float("nan")
        msg = (f"[logger] {self.key[0]} {self.key[1]}: {self.rows} cycles, "
               f"relay fired {self.fired}, comparator HIGH {p_high:.0%} of samples")
        if self.dv_fired:
            msg += f", mean dV when fired {sum(self.dv_fired) / len(self.dv_fired):+.4f} V"
        print(msg)
        if self.rows >= 20 and p_high in (0.0, 1.0):
            print("[logger] WARNING: comparator never changed state. "
                  "Check the noise amplitude at LM311 pin 2 and the threshold pot.")

    def close(self):
        if self.f:
            self.f.close()
            self.f = None


def main():
    port = pick_port()
    session = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = os.path.join("relay_logs", session)
    os.makedirs(folder, exist_ok=True)
    raw = open(os.path.join(folder, "raw_log.txt"), "w", encoding="utf-8")
    raw_lock = threading.Lock()

    def log_raw(direction, text):
        with raw_lock:
            raw.write(f"{stamp()} {direction} {text}\n")
            raw.flush()

    ser = serial.Serial(port, BAUD, timeout=0.2)
    time.sleep(2)  # the Uno resets when the port opens; give it time to boot
    print(f"[logger] connected to {port} at {BAUD} baud, saving to {folder}")

    write_lock = threading.Lock()

    def send(cmd):
        with write_lock:
            ser.write((cmd + "\n").encode("ascii", errors="ignore"))
        log_raw(">>", cmd)

    runs = RunFiles(folder)
    done = threading.Event()

    def keyboard():
        print("Commands: P3 P5 P7 NEXT STOP DEMON BLIND TAU <ms> STATUS EXIT")
        while not done.is_set():
            try:
                cmd = input().strip().upper()
            except (EOFError, KeyboardInterrupt):
                break
            if not cmd:
                continue
            if cmd in ("EXIT", "QUIT"):
                break
            send(cmd)
        done.set()

    def handle(line):
        log_raw("<<", line)
        print(line)
        parts = line.split(",")
        tag = parts[0]
        if tag == "HEADER":
            runs.set_header(parts[1:])
        elif tag in ("START", "NEXT_RUN"):
            runs.new_run()
        elif tag in ("RUN_COMPLETE", "STOPPED"):
            runs.summary()
            runs.close()
            runs.new_run()
        elif tag == "DATA":
            if runs.columns is None:
                print("[logger] no HEADER received yet; line kept in raw_log.txt only")
                send("HEADER")
            elif len(parts) - 1 != len(runs.columns):
                print("[logger] malformed DATA line; kept in raw_log.txt only")
            else:
                runs.write(parts[1:])

    send("HEADER")  # in case the boot header was missed
    threading.Thread(target=keyboard, daemon=True).start()

    pending = b""
    try:
        while not done.is_set():
            chunk = ser.readline()
            if not chunk:
                continue
            pending += chunk
            if not pending.endswith(b"\n"):
                continue  # timed out mid-line; keep it and wait for the rest
            line = pending.decode("ascii", errors="replace").strip()
            pending = b""
            if line:
                handle(line)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            send("STOP")  # never leave the relay clicking after we quit
            end = time.time() + 0.5
            while time.time() < end:
                chunk = ser.readline()
                if chunk.strip():
                    handle(chunk.decode("ascii", errors="replace").strip())
        except Exception:
            pass
        runs.summary()
        runs.close()
        ser.close()
        raw.close()
        print(f"[logger] closed. Files are in {folder}")


if __name__ == "__main__":
    main()

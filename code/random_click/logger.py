import serial
import csv
import os
import time
import threading
from datetime import datetime
from serial.tools import list_ports

PORT = "COM3"       # Change this to your Arduino COM port
BAUD = 9600

session = datetime.now().strftime("%Y%m%d_%H%M%S")
folder = os.path.join("relay_logs", session)
os.makedirs(folder, exist_ok=True)

files = {}
writers = {}
running = True

print("Available serial ports:")
for p in list_ports.comports():
    print(p.device, p.description)

ser = serial.Serial(PORT, BAUD, timeout=0.2)
time.sleep(2)

def save_record(parts):
    if len(parts) != 9:
        return

    _, phase, run, cycle, timestamp, pulse, comp, transitions, voltage = parts

    filename = f"{phase}_{run}.csv"
    path = os.path.join(folder, filename)

    if filename not in writers:
        f = open(path, "w", newline="")
        writer = csv.writer(f)
        writer.writerow([
            "phase", "run", "cycle", "time_ms",
            "relay_on_ms", "comparator",
            "transitions", "capacitor_voltage_V"
        ])
        files[filename] = f
        writers[filename] = writer

    writers[filename].writerow([
        phase, run, cycle, timestamp,
        pulse, comp, transitions, voltage
    ])

    files[filename].flush()

def command_handler():
    global running

    print("\nCommands: P3, P5, P7, NEXT, STOP, EXIT")

    while running:
        try:
            command = input("Arduino command > ").strip().upper()

            if command == "EXIT":
                running = False
                break

            if command in ["P3", "P5", "P7", "NEXT", "STOP"]:
                ser.write((command + "\n").encode())
            else:
                print("Invalid command")

        except EOFError:
            running = False
            break

thread = threading.Thread(target=command_handler, daemon=True)
thread.start()

try:
    while running:
        line = ser.readline().decode("utf-8", errors="ignore").strip()

        if line:
            print(line)

            if line.startswith("DATA,"):
                save_record(line.split(","))

finally:
    running = False

    for f in files.values():
        f.close()

    ser.close()
    print("Logger closed.")

import serial
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import deque
import re
import time
import numpy as np

# --- KONFIGURACJA ---
SERIAL_PORT = 'COM7'
BAUD_RATE = 115200
MAX_POINTS = 200

# --- INICJALIZACJA PORTU ---
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1)
    ser.reset_input_buffer()
    print(f"Połączono z {SERIAL_PORT}. Czekam na dane...")
except Exception as e:
    print(f"Błąd otwarcia portu: {e}")
    exit()

# --- BUFORY DANYCH ---
raw_buffer = deque([0.0] * MAX_POINTS, maxlen=MAX_POINTS)
ovs_buffer = deque([0.0] * MAX_POINTS, maxlen=MAX_POINTS)

temp_pattern = re.compile(r"T:\s*(-?\d+\.\d+)")


def parse_line(line_str):
    match = temp_pattern.search(line_str)
    if not match:
        return None, None
    val = float(match.group(1))

    if "RAW" in line_str:
        return "RAW", val
    elif "OVS" in line_str:
        return "OVS", val
    else:
        return None, None


# --- KONFIGURACJA WYKRESÓW (3 wiersze) ---
fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 12), sharex=True)
plt.subplots_adjust(hspace=0.3)

# WYKRES 1: RAW
line_raw, = ax1.plot([], [], color='tab:red', label='RAW', linewidth=1)
ax1.set_title('Tylko RAW (Szum)', fontsize=10, fontweight='bold')
ax1.set_ylabel('Temp [°C]')
ax1.grid(True, linestyle='--', alpha=0.5)
ax1.legend(loc="upper right")

# WYKRES 2: OVS
line_ovs, = ax2.plot([], [], color='tab:green', label='Oversampling', linewidth=2)
ax2.set_title('Tylko OVS (Stabilność)', fontsize=10, fontweight='bold')
ax2.set_ylabel('Temp [°C]')
ax2.grid(True, linestyle='--', alpha=0.5)
ax2.legend(loc="upper right")

# WYKRES 3: COMBINED (RAW + OVS)
# RAW rysujemy cieńsze i lekko przezroczyste (alpha), żeby było widać OVS "w środku"
line_comb_raw, = ax3.plot([], [], color='tab:red', label='RAW', linewidth=0.8, alpha=0.5)
line_comb_ovs, = ax3.plot([], [], color='tab:green', label='OVS', linewidth=2.5)  # OVS grubsze

ax3.set_title('PORÓWNANIE (RAW vs OVS)', fontsize=10, fontweight='bold')
ax3.set_ylabel('Temp [°C]')
ax3.set_xlabel('Próbki')
ax3.grid(True, linestyle='--', alpha=0.5)
ax3.legend(loc="upper right")


def get_y_limits(buffer, margin_percent=0.1):
    if not buffer: return 0, 30
    data = list(buffer)[-100:]
    valid = [x for x in data if x > 1.0]
    if not valid: return 0, 30

    mn, mx = min(valid), max(valid)
    diff = mx - mn
    if diff < 0.05: diff = 0.5

    margin = diff * margin_percent
    return mn - margin, mx + margin


def update(frame):
    # --- ODCZYT DANYCH ---
    while ser.in_waiting:
        try:
            line_bytes = ser.readline()
            line_str = line_bytes.decode('utf-8', errors='ignore').strip()
            dtype, val = parse_line(line_str)

            if dtype == "RAW":
                raw_buffer.append(val)
            elif dtype == "OVS":
                ovs_buffer.append(val)
        except Exception:
            pass

    # --- RYSOWANIE AX1 (RAW) ---
    line_raw.set_data(range(len(raw_buffer)), raw_buffer)
    ymin, ymax = get_y_limits(raw_buffer)
    ax1.set_ylim(ymin, ymax)
    if raw_buffer: ax1.set_title(f'RAW: {raw_buffer[-1]:.3f} °C', color='tab:red')

    # --- RYSOWANIE AX2 (OVS) ---
    line_ovs.set_data(range(len(ovs_buffer)), ovs_buffer)
    ymin, ymax = get_y_limits(ovs_buffer)
    ax2.set_ylim(ymin, ymax)
    if ovs_buffer: ax2.set_title(f'OVS: {ovs_buffer[-1]:.3f} °C', color='tab:green')

    # --- RYSOWANIE AX3 (COMBINED) ---
    line_comb_raw.set_data(range(len(raw_buffer)), raw_buffer)
    line_comb_ovs.set_data(range(len(ovs_buffer)), ovs_buffer)
    combined_data = list(raw_buffer)[-100:] + list(ovs_buffer)[-100:]
    valid_comb = [x for x in combined_data if x > 1.0]

    if valid_comb:
        mn, mx = min(valid_comb), max(valid_comb)
        diff = mx - mn
        if diff < 0.05: diff = 0.5
        margin = diff * 0.1
        ax3.set_ylim(mn - margin, mx + margin)

    ax3.set_xlim(0, MAX_POINTS)

    return line_raw, line_ovs, line_comb_raw, line_comb_ovs


ani = animation.FuncAnimation(fig, update, interval=50, blit=False, cache_frame_data=False)

plt.tight_layout()
plt.show()
ser.close()

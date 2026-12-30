# PrusaLink to Home Assistant MQTT Bridge (`prusa_poll.py`)

A lightweight Windows Python utility that polls a Prusa MK3S 3D printer running PrusaLink and publishes formatted status, live print progress, and alert codes to a local Home Assistant MQTT broker.

## Features

* **Automated Status Polling:** Checks printer state every 5 seconds via PrusaLink's `/api/printer` API using HTTP Digest Authentication.
* **Live Print Progress:** Queries `/api/job` while printing to display rounded completion percentage and G-code filename (e.g., `a143% benchy_0.2mm_PLA_MK3S`).
* **Smart Change Detection:** Publishes retained MQTT messages only when the printer state, progress percentage, or alert message changes to avoid unnecessary broker traffic.
* **Interactive Console Hotkeys:** Trigger manual status refreshes or send raw test commands directly from the terminal without interrupting the polling loop.

## Prerequisites

* **OS:** Windows (uses built-in `msvcrt` for non-blocking keyboard detection)
* **Python:** Python 3.9 or newer (required for `str.removesuffix()`)
* **Dependencies:**
  ```bash
  pip install requests paho-mqtt
  ```

## Setup & Configuration

1. **Create `secrets.py`** in the same directory as `prusa_poll.py` to store your credentials (keep this file out of version control via `.gitignore`):
   ```python
   USERNAME = "your_username"
   PASSWORD = "your_password"
   ```

2. **Verify Network Settings** at the top of `prusa_poll.py`:
   ```python
   PRINTER_HOST = "192.168.1.51"       # IP address of your PrusaLink instance
   BROKER = "192.168.1.124"            # IP address of your Home Assistant MQTT broker
   ALARM_TOPIC = "F4650BBB3ED8_ALM"    # Target MQTT topic
   ```

## Usage

Run the script from Command Prompt, PowerShell, or the VS Code integrated terminal:

```bash
python prusa_poll.py
```

### Keyboard Controls

> **Note:** The terminal window running `prusa_poll.py` must be the active/focused window for hotkeys to register.

| Key | Action |
| :--- | :--- |
| **`U`** | Interrupts the 5-second sleep timer, immediately polls the printer, and forces an MQTT publish. |
| **`I`** | Immediately publishes the raw character `"i"` to the MQTT topic. |
| **`Ctrl + C`** | Stops the script cleanly. |

## MQTT Payload Format

Status messages are published with `retain=True` using the format `a<digit><message>\n` (maximum 40 characters for `<message>`):

| Digit | PrusaLink State(s) | Example Payload | Description |
| :---: | :--- | :--- | :--- |
| **`0`** | `Operational`, `Busy` | `a0Operational\n` | Printer is idle or performing an LCD/calibration action. |
| **`1`** | `Printing` / Completion | `a143% benchy_0.2mm\n` | Actively printing (shows `%` and filename) or `a1Print Done\n` upon completion. |
| **`2`** | `Finishing` | `a2Finishing\n` | Final G-code commands running before returning to idle. |
| **`3`** | `Paused`, `Pausing`, `Cancelling` | `a3Paused - Check Printer\n` | Print paused (user pause, filament runout, `M600`/`M601`) or cancelling. |
| **`4`** | `Error` | `a4Printer Error\n` | Printer firmware/hardware fault (e.g., thermal anomaly, heater error). |
| **`5`** | `Offline` | `a5Printer Offline\n` | Printer is powered off or unreachable over the network. |

## Monitoring with `mosquitto_sub`

To monitor published messages and acknowledgments in a separate Windows terminal with timestamps:

```cmd
"C:\Program Files (x86)\Mosquitto\mosquitto_sub.exe" -h 192.168.1.124 --username <USERNAME> --pw "<PASSWORD>" -t "F4650BBB3ED8_ALM" -t "F4650BBB3ED8_ACK" -F "[@Y-@m-@d @H:@M:@S] %t: %p"
```

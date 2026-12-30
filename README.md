# PrusaPoller (Prusa MK3 to MQTT Alarm Bridge)

A lightweight Python polling bridge and Mosquitto MQTT setup that monitors an Original Prusa i3 MK3 (via PrusaLink on a Raspberry Pi) and publishes printer state transitions to a local MQTT broker for an alarm system.

## System Architecture

Show Code
Download diagram SVG

How It Works

1. Polling the RPi–Printer (192.168.1.51):
	• The 8-bit MK3 (firmware 3.12.2) with PrusaLink 0.6.1 predates Prusa's modern 32-bit xBuddy WebSocket architecture and cannot natively push MQTT messages.
	• Instead, prusa_poll.py polls PrusaLink's local REST API (http://192.168.1.51/api/printer) every 5 seconds using HTTP Digest Authentication.
2. MQTT Broker (192.168.1.124:1883):
	• Eclipse Mosquitto runs as an APP on a HomeAssistant OS on a Rpi. 
	• Messages are published with retain=True so the alarm system receives the last known printer status immediately upon connecting or reconnecting.
3. Python Polling Bridge (prusa_poll.py):
	• Edge Detection: Tracks last_state in memory and only publishes when the printer's state actually changes.
	• Lifecycle Inference: Detects transitions from Printing or Finishing back to Operational to emit a "Print Done" event rather than a generic idle state.
	• Wire Protocol Formatting: Formats payloads as a<digit><up to 40 chars>\n (e.g., a2Printing\n) and publishes them to topic F4650BBB3ED8_ALM.
	• Fault Handling: Catches network timeouts/exceptions if the Raspberry Pi goes unreachable and publishes an offline fault alert (a5Printer Offline\n).

Payload & State Mapping

Messages published to F4650BBB3ED8_ALM follow the format a<digit><message>\n (where <digit> is 0–5, <message> is truncated to 40 characters max, and \n is a Line Feed):

PrusaLink State / Event	Severity Digit	Payload Sent	Notes
Operational (Idle)
	0	a0Operational\n	Printer ready / idle
Printing / Finishing -> Operational
	1	a1Print Done\n	Inferred job completion
Printing
	2	a2Printing\n	Active print job
Finishing
	2	a2Finishing\n	Finalizing print
Unknown / Other State
	3	a3<state>\n	Fallback for unmapped states
Paused
	4	a4Paused - Check Printer\n	Filament runout or manual pause
Error
	5	a5Printer Error\n	Hardware or thermal error
Network Timeout / Unreachable
	5	a5Printer Offline\n	Raspberry Pi unreachable

Payload & State MappingExport to Sheets

Repository Structure


File / Folder	Git Status	Purpose
prusa_poll.py
	Tracked	Main polling loop, HTTP Digest client, state machine, and paho-mqtt publisher.
secrets.py
	Ignored	Local-only file storing USERNAME and PASSWORD for PrusaLink.
.gitignore
	Tracked	Excludes venv/, secrets.py, and __pycache__/ from version control.
venv/
	Ignored	Isolated Python 3.12 virtual environment (requests, paho-mqtt).

Repository StructureExport to Sheets

Setup & Usage (Windows 10)


1. Prerequisites

• Eclipse Mosquitto installed and running as a Windows service on port 1883.
• Python 3.12+ installed on Windows.

2. Local Environment Setup

1. Clone or open the project folder (C:\Users\Public\Documents\MQTT\PrusaPoller\).
2. Create and activate the virtual environment:cmd
python -m venv venv
venv\Scripts\activate
pip install requests paho-mqtt
Use code with caution.
3. Create a secrets.py file in the project root (ignored by Git) with your PrusaLink web credentials:python
USERNAME = "your_prusalink_username"
PASSWORD = "your_prusalink_password"
Use code with caution.

3. Running the Poller

With the virtual environment active, start the polling script:
cmd
venv\Scripts\activate
python prusa_poll.py
Use code with caution.

4. Monitoring Live Messages

To verify messages arriving at the broker from another terminal window:
cmd
"C:\Program Files (x86)\Mosquitto\mosquitto_sub.exe" -h 192.168.1.103 -t "F4650BBB3ED8_ALM" -v
Use code with caution.

Project Status & Roadmap

• [x] Install and expose Mosquitto MQTT broker on Windows 10 LAN (192.168.1.103:1883)
• [x] Implement HTTP Digest polling against PrusaLink (192.168.1.51)
• [x] Format payloads to a<0-5><text>\n on topic F4650BBB3ED8_ALM
• [x] Initialize Git repository with .gitignore and isolated secrets.py
• [ ] Verify severity digit mappings (0–5) against physical alarm hardware
• [ ] Automate startup via a .bat launcher / Windows Task Scheduler (or migrate service directly to the Raspberry Pi)

## Tools For Testing
### Working to a Krake 
As seen on the web interface  
<img width="656" height="456" alt="image" src="https://github.com/user-attachments/assets/b2c53f49-8a4c-4701-be97-22677d036a8a" />

### Testing with a terminal MQTT Subscription to Topic

Replace in below NAMEHERE with your User Name Replace PW with your password.  
Then paste this in a terminal window:  
```batch
"C:\Program Files (x86)\Mosquitto\mosquitto_sub.exe" ^
  -h 192.168.1.124 ^
  --username NAMEHERE ^
  --pw "PW" ^
  -t "F4650BBB3ED8_ALM" ^
  -t "F4650BBB3ED8_ACK" ^
  -F "[@Y-@m-@d @H:@M:@S] %t: %p"
```


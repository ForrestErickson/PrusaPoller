# pursa_poll.py
# 

import time
import requests
from requests.auth import HTTPDigestAuth
import paho.mqtt.client as mqtt
from secrets import USERNAME, PASSWORD

import logging
logger = logging.getLogger()
logging.basicConfig(level=logging.DEBUG)

PRINTER_URL = "http://192.168.1.51/api/printer"
# BROKER = "192.168.1.103"         # Your Windows 10 Mosquitto broker IP
BROKER = "192.168.1.124"         # HomeAssistant on RPi
ALARM_TOPIC = "F4650BBB3ED8_ALM" # Your alarm system's subscribed topic

# Map PrusaLink states to your alarm digit {0..5} and message (max 40 chars)
STATE_MAP = {
    "Operational": (0, "Operational"),
    "Printing":    (1, "Printing"),
    "Finishing":   (2, "Finishing"),
    "Paused":      (3, "Paused - Check Printer"),
    "Error":       (4, "Printer Error"),
    "Offline":     (5, "Printer Offline"),
}

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
# client.connect(BROKER, 1883, 60)
client.username_pw_set(USERNAME, PASSWORD) 
client.connect(BROKER, 1883, 60)
client.loop_start()

def send_alarm_msg(digit, text):
    # Enforce digit 0-5, max 40 characters for text, and LF (\n) termination
    clean_text = str(text)[:40]
    payload = f"a{digit}{clean_text}\n"
    client.publish(ALARM_TOPIC, payload, retain=True)
    print(f"Published to {ALARM_TOPIC}: {repr(payload)}")

last_state = None

print(f"Polling PrusaLink (192.168.1.51) -> {ALARM_TOPIC} on {BROKER}... Press Ctrl+C to stop.")

while True:
    try:
        r = requests.get(
            PRINTER_URL,
            auth=HTTPDigestAuth(USERNAME, PASSWORD),
            timeout=5
        )
        if r.status_code == 200:
            data = r.json()
            state = data["state"]["text"]

            if state != last_state:
                # Transition from Printing/Finishing back to Operational -> Print Done
                if state == "Operational" and last_state in ("Printing", "Finishing"):
                    send_alarm_msg(1, "Print Done")
                else:
                    digit, msg = STATE_MAP.get(state, (3, state))
                    send_alarm_msg(digit, msg)

                last_state = state
        else:
            print(f"HTTP {r.status_code}: Check your username or password.")

    except requests.exceptions.RequestException:
        if last_state != "Offline":
            digit, msg = STATE_MAP["Offline"]
            send_alarm_msg(digit, msg)
            last_state = "Offline"
    except Exception as e:
        print(f"Unexpected error: {e}")

    time.sleep(5)

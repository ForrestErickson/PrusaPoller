import time
import threading
import msvcrt
import requests
from requests.auth import HTTPDigestAuth
import paho.mqtt.client as mqtt
from secrets import USERNAME, PASSWORD
import logging

logger = logging.getLogger()
logging.basicConfig(level=logging.DEBUG)

PRINTER_HOST = "192.168.1.51"
PRINTER_URL = f"http://{PRINTER_HOST}/api/printer"
JOB_URL = f"http://{PRINTER_HOST}/api/job"

BROKER = "192.168.1.124"
ALARM_TOPIC = "F4650BBB3ED8_ALM"

STATE_MAP = {
    "Operational": (0, "Operational"),
    "Busy":        (0, "Printer Busy"),
    "Printing":    (1, "Printing"),
    "Finishing":   (2, "Finishing"),
    "Pausing":     (3, "Pausing Print"),
    "Paused":      (3, "Paused - Check Printer"),
    "Cancelling":  (3, "Cancelling Print"),
    "Error":       (4, "Printer Error"),
    "Offline":     (5, "Printer Offline"),
}

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set(USERNAME, PASSWORD)
client.connect(BROKER, 1883, 60)
client.loop_start()

force_update_event = threading.Event()

def send_alarm_msg(digit, text):
    clean_text = str(text)[:40]
    payload = f"a{digit}{clean_text}\n"
    client.publish(ALARM_TOPIC, payload, retain=True)
    print(f"Published to {ALARM_TOPIC}: {repr(payload)}")

def send_raw_msg(payload):
    client.publish(ALARM_TOPIC, payload, retain=True)
    print(f"Published to {ALARM_TOPIC}: {repr(payload)}")

def get_printing_text(auth):
    """Fetches progress % and filename from /api/job, formatted to <= 40 chars."""
    try:
        jr = requests.get(JOB_URL, auth=auth, timeout=5)
        if jr.status_code == 200:
            jdata = jr.json()
            pct = jdata.get("progress", {}).get("completion")
            raw_name = jdata.get("job", {}).get("file", {}).get("name") or ""
            # Strip .gcode extension to save 6 characters
            short_name = raw_name.removesuffix(".gcode")
            if pct is not None and short_name:
                return f"{round(pct)}% {short_name}"[:40]
            elif pct is not None:
                return f"Printing {round(pct)}%"
    except requests.exceptions.RequestException:
        pass
    return "Printing"

def key_listener():
    while True:
        if msvcrt.kbhit():
            key = msvcrt.getch().lower()
            if key == b"u":
                print("\n[Manual Trigger] Forcing immediate status poll & MQTT publish...")
                force_update_event.set()
            elif key == b"i":
                print("\n[Manual Trigger] Sending 'i' to MQTT...")
                send_raw_msg("i")
        time.sleep(0.05)

listener_thread = threading.Thread(target=key_listener, daemon=True)
listener_thread.start()

last_state = None
last_published = None  # Tracks (digit, msg) so percentage changes also publish
auth = HTTPDigestAuth(USERNAME, PASSWORD)

print(f"Polling PrusaLink (192.168.1.51) -> {ALARM_TOPIC} on {BROKER}...")
print("Controls: 'U' = Force status update | 'I' = Publish 'i' | Ctrl+C = Stop")

while True:
    forced = force_update_event.is_set()
    force_update_event.clear()

    try:
        r = requests.get(PRINTER_URL, auth=auth, timeout=5)
        if r.status_code == 200:
            data = r.json()
            state = data["state"]["text"]

            if state == "Operational" and last_state in ("Printing", "Finishing") and not forced:
                digit, msg = 1, "Print Done"
            elif state == "Printing":
                digit = 1
                msg = get_printing_text(auth)
            else:
                digit, msg = STATE_MAP.get(state, (3, state))

            # Publish if the message changed (new state OR new %) or user pressed 'U'
            if (digit, msg) != last_published or forced:
                send_alarm_msg(digit, msg)
                last_published = (digit, msg)

            last_state = state
        else:
            print(f"HTTP {r.status_code}: Check your username or password.")

    except requests.exceptions.RequestException:
        digit, msg = STATE_MAP["Offline"]
        if (digit, msg) != last_published or forced:
            send_alarm_msg(digit, msg)
            last_published = (digit, msg)
        last_state = "Offline"
    except Exception as e:
        print(f"Unexpected error: {e}")

    force_update_event.wait(timeout=5)

import time
import threading
import msvcrt  # Built-in Windows module for non-blocking keypress detection
import requests
from requests.auth import HTTPDigestAuth
import paho.mqtt.client as mqtt
from secrets import USERNAME, PASSWORD
import logging

logger = logging.getLogger()
logging.basicConfig(level=logging.DEBUG)

PRINTER_URL = "http://192.168.1.51/api/printer"
BROKER = "192.168.1.124"  # HomeAssistant on RPi
ALARM_TOPIC = "F4650BBB3ED8_ALM"

STATE_MAP = {
#    "Operational": (0, "Operational"),
    "Operational": (1, "Operational"),
    "Printing": (1, "Printing"),
    "Finishing": (2, "Finishing"),
    "Paused": (3, "Paused - Check Printer"),
    "Error": (4, "Printer Error"),
    "Offline": (5, "Printer Offline"),
}

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.username_pw_set(USERNAME, PASSWORD)
client.connect(BROKER, 1883, 60)
client.loop_start()

# Threading event to trigger an immediate poll and publish
force_update_event = threading.Event()


def send_alarm_msg(digit, text):
    clean_text = str(text)[:40]
    payload = f"a{digit}{clean_text}\n"
    client.publish(ALARM_TOPIC, payload, retain=True)
    print(f"Published to {ALARM_TOPIC}: {repr(payload)}")


def send_raw_msg(payload):
    """Publishes a raw string payload directly to the MQTT topic."""
    client.publish(ALARM_TOPIC, payload, retain=True)
    print(f"Published to {ALARM_TOPIC}: {repr(payload)}")


def key_listener():
    """Listens for keypresses in the terminal without blocking the main loop."""
    while True:
        if msvcrt.kbhit():
            key = msvcrt.getch().lower()
            if key == b"u":
                print("\n[Manual Trigger] Forcing immediate status poll & MQTT publish...")
                force_update_event.set()
            elif key == b"i":
                print("\n[Manual Trigger] Sending 'i' to MQTT...")
                send_raw_msg("i")
        time.sleep(0.05)  # Prevent high CPU usage


# Start the background key listener as a daemon so it exits when you press Ctrl+C
listener_thread = threading.Thread(target=key_listener, daemon=True)
listener_thread.start()

last_state = None
print(f"Polling PrusaLink (192.168.1.51) -> {ALARM_TOPIC} on {BROKER}...")
print("Controls: 'U' = Force status update | 'I' = Publish 'i' | Ctrl+C = Stop")

while True:
    # Check if the manual trigger was activated, then reset the flag
    forced = force_update_event.is_set()
    force_update_event.clear()

    try:
        r = requests.get(
            PRINTER_URL, auth=HTTPDigestAuth(USERNAME, PASSWORD), timeout=5
        )
        if r.status_code == 200:
            data = r.json()
            state = data["state"]["text"]

            # Publish if the state changed OR if the user forced an update
            if state != last_state or forced:
                if state == "Operational" and last_state in ("Printing", "Finishing") and not forced:
                    send_alarm_msg(1, "Print Done")
                else:
                    digit, msg = STATE_MAP.get(state, (3, state))
                    send_alarm_msg(digit, msg)
                last_state = state
        else:
            print(f"HTTP {r.status_code}: Check your username or password.")

    except requests.exceptions.RequestException:
        if last_state != "Offline" or forced:
            digit, msg = STATE_MAP["Offline"]
            send_alarm_msg(digit, msg)
            last_state = "Offline"
    except Exception as e:
        print(f"Unexpected error: {e}")

    # Wait 5 seconds, OR wake up immediately if 'U' is pressed
    force_update_event.wait(timeout=5)

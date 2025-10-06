#!/usr/bin/env python3
"""
Smart Public Area Safety Node - Raspberry Pi 4
Sensors: Mic (digital), IR sensor (digital), Smoke sensor (digital), DHT11
Actions: LEDs, Buzzer, Camera capture
Connection: HiveMQ MQTT (TLS) -> Node-RED
"""

import time
import threading
import os
import subprocess
import json
import ssl
import base64
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from gpiozero import LED, Buzzer, DigitalInputDevice
import board, adafruit_dht

# ----------------- Config -----------------
MQTT_BROKER = "f3b3da0ad84a408999586e9066ea14b9.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_USERNAME = "Nada31"
MQTT_PASSWORD = "Mm1234567"

# Split into several topics (Node-RED can subscribe separately)
TOPIC_TEMP = "team5/public_area/temperature"
TOPIC_HUM = "team5/public_area/humidity"
TOPIC_MOTION = "team5/public_area/motion"
TOPIC_SMOKE = "team5/public_area/smoke"
TOPIC_SOUND = "team5/public_area/sound"
TOPIC_EVENTS = "team5/public_area/events"
TOPIC_IMAGES = "team5/public_area/images"
TOPIC_CAMERA = "team5/public_area/camera_status"

LOCAL_CSV = "local_telemetry.csv"

CAMERA_ENABLED = True
CAMERA_CMD = "rpicam-still"   # change if you use raspistill or libcamera-still
CAMERA_RESOLUTION = (640, 480)

TEMP_THRESHOLD = 50.0  # deg C triggers high_temp
SOUND_DEBOUNCE = 3     # sec after sound detection

# GPIO pins
PIN_DHT11 = board.D4
PIN_IR = 17
PIN_SMOKE = 16
PIN_SOUND = 20
PIN_BUZZER = 27
PIN_LED_GREEN = 5
PIN_LED_YELLOW = 6
PIN_LED_RED = 13

# ----------------- GPIO Setup -----------------
buzzer = Buzzer(PIN_BUZZER)
led_green = LED(PIN_LED_GREEN)
led_yellow = LED(PIN_LED_YELLOW)
led_red = LED(PIN_LED_RED)

ir_sensor = DigitalInputDevice(PIN_IR, pull_up=False)
smoke_sensor = DigitalInputDevice(PIN_SMOKE, pull_up=False)
sound_sensor = DigitalInputDevice(PIN_SOUND, pull_up=False)

dht_device = adafruit_dht.DHT11(PIN_DHT11)

# ----------------- Camera -----------------
def check_camera():
    """Check if camera command works"""
    try:
        result = os.system(f"{CAMERA_CMD} -o /dev/null --timeout 1000 > /dev/null 2>&1")
        return "OK" if result == 0 else "NOT DETECTED"
    except Exception as e:
        print("[CAMERA ERROR]", e)
        return "ERROR"

def capture_image(tag="event"):
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    os.makedirs("captures", exist_ok=True)
    filename = f"captures/{tag}_{ts}.jpg"
    cmd = [CAMERA_CMD, "-o", filename, "--width", str(CAMERA_RESOLUTION[0]),
           "--height", str(CAMERA_RESOLUTION[1]), "--timeout", "1000", "--nopreview"]
    try:
        subprocess.run(cmd, check=True)
        print("[CAMERA] Photo saved:", filename)
    except Exception as e:
        print("[CAMERA ERROR]", e)
        return None
    return filename

def image_to_base64(path):
    try:
        with open(path, "rb") as f:
            b = f.read()
        return base64.b64encode(b).decode("utf-8")
    except Exception as e:
        print("[IMAGE ENCODE ERROR]", e)
        return None

# ----------------- MQTT Setup -----------------
def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected with result code", rc)

def on_disconnect(client, userdata, rc):
    print("[MQTT] Disconnected, rc=", rc)

client = mqtt.Client()
client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
client.tls_set(tls_version=ssl.PROTOCOL_TLS)
client.on_connect = on_connect
client.on_disconnect = on_disconnect
client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()

def publish_mqtt(topic: str, data, qos=1, retain=False):
    try:
        payload = json.dumps({"value": data}) if not isinstance(data, str) else data
        client.publish(topic, payload, qos=qos, retain=retain)
        print("[MQTT] Published ->", topic, payload)
    except Exception as e:
        print("[MQTT ERROR]", e)

# ----------------- Local CSV -----------------
def append_local_csv(timestamp_iso, temperature, humidity, motion, smoke, sound):
    header = "timestamp,temperature_c,humidity,motion,smoke,sound\n"
    exists = os.path.exists(LOCAL_CSV)
    try:
        with open(LOCAL_CSV, "a") as f:
            if not exists:
                f.write(header)
            f.write(f"{timestamp_iso},{temperature},{humidity},{int(motion)},{int(smoke)},{int(sound)}\n")
    except Exception as e:
        print("[CSV SAVE ERROR]", e)

# ----------------- Event handling -----------------
def handle_event(ev_type, temp=None, capture=False):
    ts = datetime.utcnow().replace(tzinfo=timezone.utc).isoformat()
    event = {
        "event": ev_type,
        "timestamp": ts,
        "temperature_c": temp
    }
    try:
        buzzer.on()
        led_red.on()
        time.sleep(1)
    finally:
        buzzer.off()
        led_red.off()

#    if capture and CAMERA_ENABLED:
#        img_path = capture_image(ev_type)
#        if img_path:
#            b64 = image_to_base64(img_path)
#            if b64:
#                publish_mqtt(TOPIC_IMAGES, {
#                    "timestamp": ts,
#                    "event": ev_type,
#                    "filename": os.path.basename(img_path),
#                    "image_b64": b64
#                })
#                event["image_filename"] = os.path.basename(img_path)

#    publish_mqtt(TOPIC_EVENTS, event)

# ----------------- Sensor loops -----------------
def loop_sound():
    last_trigger = 0
    while True:
        if sound_sensor.value == 1:
            now = time.time()
            if now - last_trigger > SOUND_DEBOUNCE:
                print("[SENSOR] sound detected")
                handle_event("noise", capture=True)
                publish_mqtt(TOPIC_SOUND, 1)
                last_trigger = now
            else:
                publish_mqtt(TOPIC_SOUND, 0)
        time.sleep(0.2)

def loop_ir():
    last_state = False
    while True:
        state = bool(ir_sensor.value)
        if state and not last_state:
            print("[SENSOR] motion detected")
            handle_event("motion", capture=True)
        publish_mqtt(TOPIC_MOTION, int(state))
        last_state = state
        time.sleep(0.2)

def loop_smoke():
    while True:
        val = int(smoke_sensor.value)
        if val == 1:
            print("[SENSOR] smoke detected")
            handle_event("smoke")
        publish_mqtt(TOPIC_SMOKE, val)
        time.sleep(1)

def loop_dht():
    while True:
        try:
            t = dht_device.temperature
            h = dht_device.humidity
            ts = datetime.utcnow().replace(tzinfo=timezone.utc).isoformat()

            # Publish separately
            publish_mqtt(TOPIC_TEMP, t if t is not None else "NaN")
            publish_mqtt(TOPIC_HUM, h if h is not None else "NaN")

            append_local_csv(ts, t, h, int(ir_sensor.value), int(smoke_sensor.value), int(sound_sensor.value))

            if t is not None and t > TEMP_THRESHOLD:
                print("[ALERT] high temperature:", t)
                handle_event("high_temp", temp=t, capture=True)

        except RuntimeError as e:
            print("[DHT] read error:", e)
        except Exception as e:
            print("[DHT] unexpected error:", e)
        time.sleep(10)

def loop_camera_status():
    while True:
        status = check_camera()
        publish_mqtt(TOPIC_CAMERA, status)
        time.sleep(30)

# ----------------- Start threaded loops -----------------
threads = [
    threading.Thread(target=loop_sound, daemon=True),
    threading.Thread(target=loop_ir, daemon=True),
    threading.Thread(target=loop_smoke, daemon=True),
    threading.Thread(target=loop_dht, daemon=True),
    threading.Thread(target=loop_camera_status, daemon=True),
]

for t in threads:
    t.start()

print("System running. Ctrl+C to exit.")
try:
    while True:
        time.sleep(0.5)
except KeyboardInterrupt:
    client.loop_stop()
    print("Stopped.")

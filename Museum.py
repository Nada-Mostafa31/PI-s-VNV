#!/usr/bin/env python3
"""
Smart Public Area Safety Node - Raspberry Pi 4
Sensors: Sound sensor (digital), IR sensor (digital), Smoke sensor (digital), DHT11
Actions: LEDs, Buzzer, Camera capture
Connection: Blynk + Secure MQTT (HiveMQ Cloud)
"""

import BlynkLib
import queue
import threading
import time
import json
import os
import subprocess
from datetime import datetime
import ssl

from gpiozero import LED, Buzzer, DigitalInputDevice
import board
import adafruit_dht
import paho.mqtt.client as mqtt


# ----------------- Config -----------------

# --- HiveMQ Cloud secure MQTT settings ---
MQTT_BROKER = "1b14277679694b60aa7438f6116823b6.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_TOPIC = "team5/public_area"
MQTT_USERNAME = "Nada131"
MQTT_PASSWORD = "Sic1122004"

CAMERA_ENABLED = True
TEMP_THRESHOLD = 60.0

# GPIO pins (adjust to your wiring)
PIN_DHT11 = board.D4
PIN_IR = 17
PIN_SMOKE = 16
PIN_SOUND = 20
PIN_BUZZER = 27
PIN_LED_GREEN = 5
PIN_LED_YELLOW = 6
PIN_LED_RED = 13

# ----------------- Hardware setup -----------------
buzzer = Buzzer(PIN_BUZZER)
led_green = LED(PIN_LED_GREEN)
led_yellow = LED(PIN_LED_YELLOW)
led_red = LED(PIN_LED_RED)
ir_sensor = DigitalInputDevice(PIN_IR, pull_up=False)
smoke_sensor = DigitalInputDevice(PIN_SMOKE, pull_up=False)
sound_sensor = DigitalInputDevice(PIN_SOUND, pull_up=False)

dht_device = adafruit_dht.DHT11(PIN_DHT11)

def led_set(green=False, yellow=False, red=False):
    led_green.value = 1 if green else 0
    led_yellow.value = 1 if yellow else 0
    led_red.value = 1 if red else 0

# ----------------- Blynk Setup & queue -----------------

BLYNK_AUTH_TOKEN = "yI2np_RtdvbitTInHN0DQa120quz1JT4"
blynk = BlynkLib.Blynk(BLYNK_AUTH_TOKEN, server='blynk.cloud', port=443)


# Virtual Pin Mapping (match your dashboard)
VPIN_RED_LED = 4
VPIN_YELLOW_LED = 5
VPIN_GREEN_LED = 6
VPIN_BUZZER = 8
VPIN_TEMP = 0
VPIN_HUM = 1
VPIN_SMOKE = 2
VPIN_SOUND = 3
VPIN_MOTION =7
blynk_queue = queue.Queue()

def enqueue_blynk_write(pin, value):
    """Thread-safe: enqueue a virtual pin write"""
    blynk_queue.put(("write", pin, value))

def enqueue_blynk_notify(message):
    """Thread-safe: enqueue a notification message"""
    blynk_queue.put(("notify", message))

def schedule_reset(pin, delay=2.0):
    """Reset a virtual pin to 0 after a delay"""
    def _enqueue_reset():
        blynk_queue.put(("write", pin, 0))
    t = threading.Timer(delay, _enqueue_reset)
    t.daemon = True
    t.start()

# --- The main Blynk loop to flush queued events ---
def blynk_loop():
    """Call inside your main loop to send writes + run Blynk"""
    while not blynk_queue.empty():
        task = blynk_queue.get()
        if task[0] == "write":
            _, pin, val = task
            blynk.virtual_write(pin, val)
        elif task[0] == "notify":
            _, msg = task
            # For Blynk 2.0, notifications are configured in web/app UI.
            # If your template supports it, you can call event/logging API:
            # Example: blynk.log_event('your_event', msg)
            try:
                blynk.log_event("generic_event", msg)  # create event in template
            except Exception as e:
                print("[BLYNK notify error]", e)

    # Always call Blynk run
    blynk.run()

# ----------------- MQTT Setup -----------------
client = mqtt.Client()
client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
# enable TLS
client.tls_set(tls_version=ssl.PROTOCOL_TLS)
client.reconnect_delay_set(min_delay=1, max_delay=120)
try:
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.loop_start()
    print("[MQTT] Connected to broker:", MQTT_BROKER)
except Exception as e:
    print("[MQTT ERROR] Connect failed:", e)

def publish_mqtt(data: dict):
    try:
        payload = json.dumps(data)
        client.publish(MQTT_TOPIC, payload)
        print("[MQTT] Published:", payload)
    except Exception as e:
        print("[MQTT ERROR]", e)

# ----------------- Camera -----------------
CAPTURE_DIR = "captures"
os.makedirs(CAPTURE_DIR, exist_ok=True)

def capture_image(tag="event"):
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    filename = f"{CAPTURE_DIR}/{tag}_{ts}.jpg"
    cmd = ["rpicam-still", "-o", filename, "--width", "640", "--height", "480", "--timeout", "1000", "--nopreview"]
    try:
        subprocess.run(cmd, check=True)
        print("[CAMERA] Photo saved:", filename)
    except subprocess.CalledProcessError as e:
        print("[CAMERA ERROR]", e)
    return filename

# ----------------- Event Handlers (enqueue Blynk actions + publish MQTT) -----------------
def handle_event_common(ev):
    """Common actions: capture optional image, publish MQTT, enqueue Blynk actions"""
    print("[EVENT] Handling:", ev)
    # local feedback
    if ev.get("type") == "noise":
        led_set(red=True)
    elif ev.get("type") == "motion":
        led_set(yellow=True)
    elif ev.get("type") == "smoke":
        led_set(red=True)

    # capture
    telemetry = {"event": ev, "ts": datetime.utcnow().isoformat() + "Z"}
    if CAMERA_ENABLED and ev.get("capture", False):
        img = capture_image(ev["type"])
        telemetry["image_saved"] = img

    # publish MQTT (non-blocking)
    publish_mqtt(telemetry)

    # enqueue Blynk actions (do NOT call blynk virtual_write from threads)
    etype = ev.get("type")
    if etype == "noise":
        enqueue_blynk_write(VPIN_SOUND, 1)
        enqueue_blynk_notify("🔊 Loud noise detected!")
        schedule_reset(VPIN_SOUND, delay=2.0)
    elif etype == "motion":
        enqueue_blynk_write(VPIN_MOTION, 1)
        enqueue_blynk_notify("🚶 Motion detected!")
        schedule_reset(VPIN_MOTION, delay=2.0)
    elif etype == "smoke":
        enqueue_blynk_write(VPIN_SMOKE, 1)
        enqueue_blynk_notify("🚨 Smoke detected!")
        schedule_reset(VPIN_SMOKE, delay=2.0)
    elif etype == "high_temp":
        enqueue_blynk_notify("🔥 High temperature detected!")

    # also update LED/Buzzer widget mapping (mirror physical state)
    enqueue_blynk_write(VPIN_RED_LED, 1 if led_red.value else 0)
    enqueue_blynk_write(VPIN_YELLOW_LED, 1 if led_yellow.value else 0)
    enqueue_blynk_write(VPIN_GREEN_LED, 1 if led_green.value else 0)
    enqueue_blynk_write(VPIN_BUZZER, 1 if buzzer.value else 0)

    # return local LED to green after short period (visual)
    def reset_local_leds():
        led_set(green=True)
    threading.Timer(2.0, reset_local_leds).start()

# ----------------- Sensor thread loops -----------------
def loop_sound():
    while True:
        try:
            if sound_sensor.value == 1:
                ev = {"type": "noise", "capture": True}
                handle_event_common(ev)
                # cooldown so you don't trigger repeatedly
               
                time.sleep(3)
        except Exception as e:
            print("[loop_sound error]", e)
        time.sleep(0.1)

def loop_ir():
    last = 0
    while True:
        try:
            state = ir_sensor.value
            if state and not last:
                ev = {"type": "motion", "capture": True}
                handle_event_common(ev)
            last = state
        except Exception as e:
            print("[loop_ir error]", e)
        time.sleep(0.2)

def loop_smoke():
    while True:
        try:
            state = smoke_sensor.value
            if state == 1:
                ev = {"type": "smoke", "capture": False}
                handle_event_common(ev)
        except Exception as e:
            print("[loop_smoke error]", e)
        time.sleep(3)

def loop_dht():
    while True:
        try:
            t = dht_device.temperature
            h = dht_device.humidity
            if t is not None and h is not None:
                data = {"temperature_c": t, "humidity": h, "ts": datetime.utcnow().isoformat() + "Z"}
                publish_mqtt(data)
                # enqueue writes for the gauges
                enqueue_blynk_write(VPIN_TEMP, t)
                enqueue_blynk_write(VPIN_HUM, h)
            if t is not None and t > TEMP_THRESHOLD:
                ev = {"type": "high_temp", "temp": t}
                handle_event_common(ev)
        except RuntimeError:
            # DHT read failed (normal), just ignore and try again
            pass
        except Exception as e:
            print("[loop_dht error]", e)
        time.sleep(10)

# ----------------- Main: process Blynk queue and run -----------------
def process_blynk_queue_once():
    """Called from main loop — performs actual blynk API calls"""
    while not blynk_queue.empty():
        item = blynk_queue.get()
        typ = item[0]
        try:
            if typ == "write":
                _, pin, val = item
                try:
                    blynk.virtual_write(pin, val)
                    print(f"[BLYNK] virtual_write V{pin}={val}")
                except Exception as e:
                    print("[BLYNK ERROR] write:", e)
            elif typ == "notify":
                _, msg = item
                try:
                    blynk.notify(msg)
                    print("[BLYNK] notify:", msg)
                except Exception as e:
                    print("[BLYNK ERROR] notify:", e)
            else:
                print("[BLYNK] unknown queue item:", item)
        except Exception as e:
            print("[BLYNK queue processing error]", e)
        finally:
            blynk_queue.task_done()

# ----------------- Start -----------------
if __name__ == "__main__":
    led_set(green=True)
    print("System running. Press Ctrl+C to exit.")

    threads = [
        threading.Thread(target=loop_sound, daemon=True),
        threading.Thread(target=loop_ir, daemon=True),
        threading.Thread(target=loop_smoke, daemon=True),
        threading.Thread(target=loop_dht, daemon=True)
    ]
    for t in threads:
        t.start()

    try:
        while True:
            # keep Blynk connection alive
            try:
                blynk_loop()
            except Exception as e:
                print("[BLYNK ERROR] run():", e)
            # process queued Blynk actions (writes & notifications)
            process_blynk_queue_once()
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("Stopped by user")
    finally:
        # cleanup
        try:
            client.loop_stop()
            client.disconnect()
        except:
            pass
        led_set()
        buzzer.off()
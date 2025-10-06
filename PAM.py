from gpiozero import DigitalInputDevice, Buzzer, LED
import time
import json
import subprocess
from datetime import datetime

# === Configuration ===
TEAM_NAME = "team5"
COMPONENT = "noise_surveillance"
SOUND_PIN = 18
BUZZER_PIN = 2
LED_PIN = 3
SERVER_IP = "10.172.2.52"
SERVER_USER = "pi"
SERVER_PATH = "/home/pi/myvnv/team5/"

# === GPIO Setup ===
sound_sensor = DigitalInputDevice(SOUND_PIN,  pull_up=False)
buzzer = Buzzer(BUZZER_PIN)
red_led = LED(LED_PIN)

def timestamp_utc():
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

def capture_photo(filename):
    cmd = [
        "rpicam-still",
        "-o", filename,
        "--width", "1280",
        "--height", "720",
        "--timeout", "1000",
        "--nopreview"
    ]
    try:
        subprocess.run(cmd, check=True)
        print(f"Photo captured: {filename}")
    except subprocess.CalledProcessError as e:
        print("Error capturing photo:", e)

def create_json(photo_filename):
    data = {
        "team": TEAM_NAME,
        "component": COMPONENT,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "data": {
            "sound_detected": True,
            "buzzer": "on",
            "red_led": "on",
            "image_filename": photo_filename
        }
    }

    json_filename = photo_filename.replace(".jpg", ".json")
    with open(json_filename, "w") as f:
        json.dump(data, f, indent=4)
    print(f"JSON file created: {json_filename}")
    return json_filename

def send_file(filepath):
    cmd = [
        "scp",
        filepath,
        f"{SERVER_USER}@{SERVER_IP}:{SERVER_PATH}"
    ]
    print(f"Sending {filepath} to server...")
    try:
        subprocess.run(cmd, check=True)
        print("File sent successfully")
    except subprocess.CalledProcessError:
        print("Failed to send file")

# === Main Program Loop ===
print("Listening for loud sounds... Press Ctrl+C to stop.")

try:
    while True:
        print(f"Sound Sensor Value: {sound_sensor.value}")
        if sound_sensor.value == 1:
            print("Loud sound detected")
            buzzer.on()
            red_led.on()

            timestamp = timestamp_utc()
            photo_file = f"{TEAM_NAME}-{COMPONENT}-{timestamp}.jpg"
            capture_photo(photo_file)

            json_file = create_json(photo_file)
            send_file(json_file)

            time.sleep(3)  # Keep buzzer/LED on for 3 sec
            buzzer.off()
            red_led.off()
            time.sleep(2)  # Cooldown before next detection

        time.sleep(0.1)

except KeyboardInterrupt:
    print("Program stopped by user")
finally:
    buzzer.off()
    red_led.off()
    

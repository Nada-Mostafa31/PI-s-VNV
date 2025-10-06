import time
from gpiozero import LED, Servo, DistanceSensor
from BlynkLib import Blynk
#import board

# Example for GPIO4
#dhtDevice = adafruit_dht.DHT11(21)   # pass BCM number directly


# --- Blynk setup ---
BLYNK_AUTH = "pDQSRQNI2IV7aVN4zV6vL9GqSGlp2gAj"   
blynk = Blynk(BLYNK_AUTH,server='blynk.cloud',port=80)


# --- LEDs setup ---
leds = [
    LED(2),
    LED(4),
    LED(17),
    LED(27),
    LED(22)
]

# --- Servo setup ---
servo = Servo(9)
ultrasonic = DistanceSensor(echo=23, trigger=24)

def turn_on_led(index):
    """Turn on only one LED by index, turn off the rest."""
    for i, led in enumerate(leds):
        if i == index:
            led.on()
        else:
            led.off()

# --- Blynk handler for Servo control ---
@blynk.VIRTUAL_WRITE(2)   # V2 -> Slider
def control_servo(value):
    angle = int(value[0])
    servo.value = (angle - 90) / 90.0
    print(f"Servo angle set to {angle}")

# --- Main loop ---
while True:
    blynk.run()

    try:
        # Read ultrasonic distance (in meters ? convert to cm)
        distance_cm = ultrasonic.distance * 100
        distance_cm = round(distance_cm, 2)

        print(f"Distance = {distance_cm} cm")

        # --- Send distance to Blynk ---
        blynk.virtual_write(0, distance_cm)   # V0 -> Gauge/Display widget

        # --- LED logic based on distance ---
        if distance_cm > 100:
            turn_on_led(4)
        elif 70 < distance_cm <= 100:
            leds[4].on(); leds[3].on()
        elif 40 < distance_cm <= 70:
            leds[4].on(); leds[3].on(); leds[2].on()
        elif 20 < distance_cm <= 40:
            leds[4].on(); leds[3].on(); leds[2].on(); leds[1].on()
        else:
            for led in leds:
                led.on()

    except Exception as e:
        print("Ultrasonic read error:", e)

    time.sleep(1)

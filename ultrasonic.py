import RPi.GPIO as GPIO
import time
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import deque

# --- GPIO Pins ---
TRIG = 2
ECHO = 3
yellowLED = 15
redLED = 14
SERVO_PIN = 13 # Must be PWM-capable pin like GPIO18

# --- GPIO Setup ---
GPIO.setmode(GPIO.BCM)
GPIO.setup(TRIG, GPIO.OUT)
GPIO.setup(ECHO, GPIO.IN)
GPIO.setup(yellowLED, GPIO.OUT)
GPIO.setup(redLED, GPIO.OUT)
GPIO.setup(SERVO_PIN, GPIO.OUT)

# --- Servo Setup ---
servo = GPIO.PWM(SERVO_PIN, 50)  # 50Hz PWM for servo
servo.start(0)  # Initial position

# --- Data Storage for Plot ---
time_data = deque(maxlen=60)
distance_data = deque(maxlen=60)

# --- Plot Setup ---
plt.style.use("seaborn-v0_8")
fig, ax = plt.subplots()
line, = ax.plot([], [], lw=2)

ax.set_ylim(0, 100)
ax.set_xlim(0, 60)
ax.set_ylabel("Distance (cm)")
ax.set_xlabel("Time (s)")
ax.set_title("Live Ultrasonic Distance with Servo Feedback")

start_time = time.time()

# --- Distance Function ---
def get_distance():
    GPIO.output(TRIG, False)
    time.sleep(0.000002)
    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)

    timeout = time.time() + 0.04
    while GPIO.input(ECHO) == 0:
        pulse_start = time.time()
        if pulse_start > timeout:
            return None

    while GPIO.input(ECHO) == 1:
        pulse_end = time.time()
        if pulse_end - pulse_start > 0.04:
            return None

    pulse_duration = pulse_end - pulse_start
    distance = pulse_duration * 17150
    return distance

def distance_to_angle(dist):
    if dist <= 10:
        return 0
    elif dist <= 30:
        return 90
    elif dist <= 100:
        return 180
    else:
        return 180  # cap at max

# --- Helper: Move servo to angle ---
def move_servo(angle):
    # Map angle (0-180) to duty cycle (2.5 to 12.5)
    duty = 2.5 + (angle / 18.0)
    servo.ChangeDutyCycle(duty)
    time.sleep(0.3)
    servo.ChangeDutyCycle(0)  # Stop sending signal

# --- Animation Update Function ---
def update(frame):
    current_time = time.time() - start_time
    dist = get_distance()

    if dist is None or dist <= 0 or dist > 400:
        dist = 0

    time_data.append(current_time)
    distance_data.append(dist)

    # --- LED Feedback ---
    GPIO.output(yellowLED, dist < 20)
    GPIO.output(redLED, dist >= 20)

    # --- Servo Feedback ---
    angle = distance_to_angle(dist)
    move_servo(angle)

    # --- Plot Update ---
    line.set_data(time_data, distance_data)
    ax.set_xlim(max(0, current_time - 60), current_time + 1)
    return line,

# --- Create Animation ---
anim = animation.FuncAnimation(
    fig, update, interval=500, cache_frame_data=False
)

# --- Show Plot ---
try:
    plt.tight_layout()
    plt.show()

except KeyboardInterrupt:
    print("Interrupted by user")

finally:
    servo.stop()
    GPIO.cleanup()
    print("GPIO and Servo cleaned up. Exiting.")

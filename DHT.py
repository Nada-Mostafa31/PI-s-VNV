import board
import digitalio
import pwmio
import adafruit_dht
import time
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation

# --- Setup Pins ---
yellowLED = digitalio.DigitalInOut(board.D17)
yellowLED.direction = digitalio.Direction.OUTPUT

redLED = digitalio.DigitalInOut(board.D27)
redLED.direction = digitalio.Direction.OUTPUT

# --- Servo PWM on GPIO18 (PWM-capable pin) ---
servo_pwm = pwmio.PWMOut(board.D13, frequency=50)

# --- DHT Sensor on GPIO4 ---
dht = adafruit_dht.DHT11(board.D22)  # Correct GPIO4 pin

# --- Data Arrays ---
buffer_size = 60
temp_data = np.ones(buffer_size) * 20.0
time_data = np.arange(-buffer_size + 1, 1, 1)  # -59 to 0 seconds ago

# --- Plot Setup ---
plt.style.use("seaborn-v0_8")
fig, ax = plt.subplots()
line, = ax.plot([], [], lw=2)

ax.set_ylim(0, 50)
ax.set_xlim(-buffer_size + 1, 0)
ax.set_ylabel("Temperature (C)")
ax.set_xlabel("Time (s ago)")
ax.set_title("Live Temperature Reading with Servo & LED Feedback")

# --- Servo Angle to Duty Cycle (2.5% to 12.5%) ---
def angle_to_duty_cycle(angle):
    min_duty = 2.5
    max_duty = 12.5
    return (angle / 180.0) * (max_duty - min_duty) + min_duty

# --- Move Servo ---
def move_servo(angle):
    duty_cycle_percent = angle_to_duty_cycle(angle)
    duty_16bit = int(duty_cycle_percent / 100 * 65535)
    servo_pwm.duty_cycle = duty_16bit
    time.sleep(0.3)
    servo_pwm.duty_cycle = 0  # Stop signal to prevent jitter

# --- Temp to Angle Mapping ---
def temp_to_angle(temp):
    if temp < 20:
        return 0
    elif temp < 25:
        return 90
    else:
        return 180

# --- Animation Update Function ---
def update(frame):
    global temp_data

    try:
        temperature = dht.temperature
        humidity = dht.humidity
    except RuntimeError as e:
        print(f"DHT read error: {e}")
        return line,

    if temperature is None:
        print("Temperature read failed.")
        return line,

    print(f"Temp: {temperature:.1f}C | Humidity: {humidity:.1f}%")

    # Shift and update data
    temp_data = np.roll(temp_data, -1)
    temp_data[-1] = temperature

    # LED control
    yellowLED.value = 25 <= temperature < 30
    redLED.value = temperature >= 30

    # Servo movement
    angle = temp_to_angle(temperature)
    move_servo(angle)

    # Plot update
    line.set_data(time_data, temp_data)
    return line,

# --- Create Animation ---
anim = animation.FuncAnimation(
    fig,
    update,
    interval=2000,
    cache_frame_data=False
)

# --- Run Program ---
try:
    plt.tight_layout()
    plt.show()

except KeyboardInterrupt:
    print("Interrupted by user.")

finally:
    servo_pwm.deinit()
    dht.exit()
    yellowLED.deinit()
    redLED.deinit()
    print("Cleaned up.")

try:
    temperature = dht.temperature
    humidity = dht.humidity
    if temperature is None or humidity is None:
        print("Sensor reading failed or sensor disconnected.")
    else:
        print(f"Temp: {temperature}C, Humidity: {humidity}%")
except RuntimeError as e:
    print(f"Reading error: {e}")


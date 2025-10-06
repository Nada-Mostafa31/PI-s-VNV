from flask import Flask, render_template
from gpiozero import LED
import threading
import bluetooth

# Flask app
app = Flask(__name__)

# Setup LED on GPIO pin 18
led = LED(14)

# Flask routes
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/led/<state>")
def led_control(state):
    if state == "on":
        led.on()
        return "LED is ON"
    elif state == "off":
        led.off()
        return "LED is OFF"
    else:
        return "Invalid command"

# Bluetooth server (runs in background thread)
def bluetooth_server():
    server_sock = bluetooth.BluetoothSocket(bluetooth.RFCOMM)
    server_sock.bind(("", bluetooth.PORT_ANY))
    server_sock.listen(1)

    port = server_sock.getsockname()[1]
    print("Bluetooth server started on RFCOMM channel", port)

    client_sock, client_info = server_sock.accept()
    print("Accepted connection from", client_info)

    try:
        while True:
            data = client_sock.recv(1024).decode().strip().lower()
            if data == "on":
                led.on()
                print("LED ON (Bluetooth)")
            elif data == "off":
                led.off()
                print("LED OFF (Bluetooth)")
            else:
                print("Unknown command:", data)
    except:
        print("Bluetooth disconnected")
        client_sock.close()
        server_sock.close()
        led.off()

if __name__ == "__main__":
    # Run Bluetooth server in separate thread
    threading.Thread(target=bluetooth_server, daemon=True).start()

    # Run Flask web server
    app.run(host="0.0.0.0", port=5000)


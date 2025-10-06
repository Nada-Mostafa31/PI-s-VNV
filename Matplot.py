# analyze_telemetry.py
import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv('/home/pi/myvnv/local_telemetry.csv', parse_dates=['timestamp'])
df = df.sort_values('timestamp')

# Temperature time series
plt.figure()
plt.plot(df['timestamp'], df['temperature_c'])
plt.title('Temperature over time')
plt.xlabel('Time')
plt.ylabel('Temperature (°C)')
plt.xticks(rotation=30)
plt.tight_layout()
plt.savefig('temperature_plot.png')

# Humidity
plt.figure()
plt.plot(df['timestamp'], df['humidity'])
plt.title('Humidity over time')
plt.xlabel('Time')
plt.ylabel('Humidity (%)')
plt.xticks(rotation=30)
plt.tight_layout()
plt.savefig('humidity_plot.png')

print("Plots saved: temperature_plot.png, humidity_plot.png")

import psutil
from gpiozero import LED


redLED=LED(14)
yellowLED=LED(15)

Disk_Usage=psutil.disk_usage('/').percent
while True:

	if 80> Disk_Usage>50:
		yellowLED.on()
	if Disk_Usage>80:
		redLED.on()
		yellowLED.on()
	print(Disk_Usage)
	f=open("LED.txt",'a')
	f.write(Disk_Usage)
	f.close()

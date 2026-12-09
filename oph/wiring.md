
ultrasonic 5v R
power main 5v R2
groudn main gnd R
groudn ultrasonic gnd L 
GPIO  10 Trig
GPIO  9 Echo

Motor 
Red Even
Black odd

L motor 
EnA GPIO 21 R
EnB GPIO 20 R
In1 GPIO 16 R
IN2 GPIO 12 R
IN3 GPIO 1 R
IN4 GPIO 7 R

R motor 
EnA GPIO 8 R
EnB GPIO 25 R
In1 GPIO 24 R
IN2 GPIO 23 R
IN3 GPIO 18 R
IN4 GPIO 15 R

press 1 front left
2 front right
3 back left
4 back right

2 (front right) and 4 (back right) spin backward - 1 and 3 spin forward correctly.

Ultrasonic sensors (BCM numbers, header pin in brackets)
Ultrasonic 1 front: Trig GPIO 10 (19), Echo GPIO 9 (21), GND header pin 9
Ultrasonic 2 right: Trig GPIO 2 (3), Echo GPIO 3 (5), GND header pin 14
Ultrasonic 3 left: Trig GPIO 27 (13), Echo GPIO 17 (11), GND header pin 20
All three VCC: header pin 2 (5V), one wire split into three

Echo is 5V from the sensor: every Echo needs a voltage divider before the Pi pin.
GPIO 2 and 3 have fixed 1.8k pull-ups to 3.3V (they are the I2C pins), so a 1k/2k
divider on GPIO 3 reads LOW at about 0.9V, close to the Pi limit. Use about 330 ohm
from Echo to the pin and 680 ohm from the pin to ground there (calculated, not
measured). Keep I2C off in raspi-config.

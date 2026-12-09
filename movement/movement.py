import RPi.GPIO as GPIO
import time

# Orientation: battery = North (front), Raspberry Pi = South (back)

# Board 1 - Left side
ENA_L = 21  # enables IN1/IN2
ENB_L = 20  # enables IN3/IN4
IN1 = 16
IN2 = 12
IN3 = 1
IN4 = 7

# Board 2 - Right side
ENA_R = 8  # enables IN5/IN6
ENB_R = 25  # enables IN7/IN8
IN5 = 24
IN6 = 23
IN7 = 18
IN8 = 15

# Ultrasonic (HC-SR04), three of them: name -> (TRIG, ECHO), BCM numbers.
# Ultrasonic 1 = front, 2 = right, 3 = left.
# GPIO 2 and 3 are the I2C pins (fixed 1.8k pull-ups to 3.3V): keep I2C off in
# raspi-config, and use a small ECHO divider on GPIO 3 (see oph/wiring.md).
SENSORS = {
    "front": (10, 9),    # ultrasonic 1
    "right": (2, 3),     # ultrasonic 2
    "left": (27, 17),    # ultrasonic 3
}
TRIG, ECHO = SENSORS["front"]  # the old single-sensor names
SENSOR_GAP_S = 0.03  # quiet time between sensors, so one does not hear another's echo

DEFAULT_SPEED = 60  # duty cycle %
# Strafing runs each board's two channels in opposite directions at once,
# which on cheap L298N-style boards can couple electrical noise between
# channels and glitch the H-bridge. Lower speed = lower current/back-EMF.
DEFAULT_STRAFE_SPEED = 55  # duty cycle %
OBSTACLE_CM = 15  # minimum clearance before forward drive is blocked

# If a wheel drives backward when told to go forward, it's physically wired
# backward. Use MecanumDrive.test_wheel("fl"/"fr"/"rl"/"rr") to find which
# one, then flip its flag here.
WHEEL_INVERT = {"fl": False, "fr": True, "rl": False, "rr": True}

# If strafing drifts at an angle or spins instead of going straight sideways,
# the wheels aren't spinning at exactly matched speeds even at the same duty
# cycle - lower the trim on whichever wheel is "winning" until it cancels
# out. Keep effective duty (speed * trim) within roughly 45-60: lower stalls
# some motors, higher tends to reintroduce the same-board electrical glitch.
WHEEL_TRIM = {"fl": 0.9, "fr": 0.9, "rl": 1.0, "rr": 1.0}

# A motor starting from a dead stop draws far more current (stall/inrush
# current) than one already spinning - jumping straight to full duty cycle
# on a cold wheel was sagging the shared battery rail enough to brown out
# the Pi (confirmed via `vcgencmd get_throttled` / dmesg "Undervoltage
# detected!"), which drops the SSH session. With no separate power supply
# available for the Pi, softening that edge in code is the main lever
# left: ramp duty cycle up over SOFT_START_STEPS steps instead of setting
# it in one jump, but ONLY for a wheel that's actually starting from
# stopped/reversing (see set_wheels) - a wheel already spinning the same
# direction just gets its duty updated directly, so repeated per-frame
# commands at a steady speed aren't slowed down by this.
SOFT_START_STEPS = 5
SOFT_START_STEP_DELAY_S = 0.03  # ~150ms total ramp
SOFT_START_MIN_DUTY = 20  # below MecanumDrive's practical minimum anyway

# Each wheel is driven independently so we can strafe/rotate, not just go
# left/right. FL = IN1/IN2 (ENA_L), RL = IN3/IN4 (ENB_L), FR = IN7/IN8
# (ENB_R), RR = IN5/IN6 (ENA_R). Left and right boards each have their own,
# DIFFERENT front/rear channel order (confirmed with test_wheel() - do not
# assume they match; re-check after any wiring change).


class MecanumDrive:
    def __init__(self, speed=DEFAULT_SPEED, strafe_speed=DEFAULT_STRAFE_SPEED):
        self.speed = speed
        self.strafe_speed = strafe_speed

        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)

        GPIO.setup(ENA_L, GPIO.OUT)
        GPIO.setup(ENB_L, GPIO.OUT)
        GPIO.setup(ENA_R, GPIO.OUT)
        GPIO.setup(ENB_R, GPIO.OUT)
        GPIO.setup(IN1, GPIO.OUT)
        GPIO.setup(IN2, GPIO.OUT)
        GPIO.setup(IN3, GPIO.OUT)
        GPIO.setup(IN4, GPIO.OUT)
        GPIO.setup(IN5, GPIO.OUT)
        GPIO.setup(IN6, GPIO.OUT)
        GPIO.setup(IN7, GPIO.OUT)
        GPIO.setup(IN8, GPIO.OUT)
        for trig, echo in SENSORS.values():
            GPIO.setup(trig, GPIO.OUT)
            GPIO.setup(echo, GPIO.IN)
            GPIO.output(trig, GPIO.LOW)

        self._pwm = {
            "fl": GPIO.PWM(ENA_L, 1000),
            "rl": GPIO.PWM(ENB_L, 1000),
            "rr": GPIO.PWM(ENA_R, 1000),
            "fr": GPIO.PWM(ENB_R, 1000),
        }
        for pwm in self._pwm.values():
            pwm.start(0)

        self._pins = {
            "fl": (IN1, IN2),
            "fr": (IN7, IN8),
            "rl": (IN3, IN4),
            "rr": (IN5, IN6),
        }
        # Tracks each wheel's last commanded direction (1/-1/0) so
        # set_wheels can tell a fresh start/reversal (needs a soft-start
        # ramp) apart from a repeated per-frame command at a speed it's
        # already spinning at (doesn't).
        self._last_direction = {"fl": 0, "fr": 0, "rl": 0, "rr": 0}

    # -- low-level -----------------------------------------------------

    def _wheel(self, pin_a, pin_b, forward):
        GPIO.output(pin_a, GPIO.LOW if forward else GPIO.HIGH)
        GPIO.output(pin_b, GPIO.HIGH if forward else GPIO.LOW)

    def _wheel_stop(self, pin_a, pin_b):
        GPIO.output(pin_a, GPIO.LOW)
        GPIO.output(pin_b, GPIO.LOW)

    def set_wheels(self, fl, fr, rl, rr, speed=None):
        # Each arg is 1 (forward), -1 (backward), or 0 (stop).
        # speed: custom duty cycle % for this call (defaults to self.speed).
        if speed is None:
            speed = self.speed
        wheels = {"fl": fl, "fr": fr, "rl": rl, "rr": rr}

        ramp_targets = {}  # name -> target duty, for wheels needing a soft start
        for name, direction in wheels.items():
            pin_a, pin_b = self._pins[name]
            if direction == 0:
                self._wheel_stop(pin_a, pin_b)
                self._pwm[name].ChangeDutyCycle(0)
                self._last_direction[name] = 0
                continue

            was_moving_same_way = self._last_direction[name] == direction
            self._last_direction[name] = direction

            if WHEEL_INVERT[name]:
                direction = -direction
            self._wheel(pin_a, pin_b, forward=direction > 0)
            duty = min(100, max(0, speed * WHEEL_TRIM[name]))

            if was_moving_same_way:
                # Already spinning this way - just update duty, no ramp.
                # Keeps repeated per-frame commands at a steady speed from
                # being slowed down by a ramp that only matters for a cold
                # start/reversal.
                self._pwm[name].ChangeDutyCycle(duty)
            else:
                ramp_targets[name] = duty

        if ramp_targets:
            self._soft_start(ramp_targets)

    def _soft_start(self, targets):
        # Ramps each wheel in `targets` (name -> target duty) from
        # SOFT_START_MIN_DUTY up to its target over SOFT_START_STEPS steps,
        # instead of jumping straight there - see the SOFT_START_* comment
        # above WHEEL_TRIM for why (tapers the inrush current of a motor
        # starting from rest, which was enough to brown out the shared
        # battery rail the Pi's power is also drawn from).
        for step in range(1, SOFT_START_STEPS + 1):
            frac = step / SOFT_START_STEPS
            for name, target_duty in targets.items():
                start_duty = min(SOFT_START_MIN_DUTY, target_duty)
                ramped = start_duty + (target_duty - start_duty) * frac
                self._pwm[name].ChangeDutyCycle(max(0, min(100, ramped)))
            if step < SOFT_START_STEPS:
                time.sleep(SOFT_START_STEP_DELAY_S)

    def test_wheel(self, name):
        # Spins one wheel forward in isolation, for calibrating WHEEL_INVERT
        directions = {"fl": 0, "fr": 0, "rl": 0, "rr": 0}
        directions[name] = 1
        self.set_wheels(**directions)

    # -- movement (all accept an optional custom speed) -----------------

    def stop(self):
        self.set_wheels(0, 0, 0, 0)

    def forward(self, speed=None):
        # Ultrasonic obstacle check disabled for now - see get_distance()
        # if you want to re-enable a distance gate here.
        self.set_wheels(1, 1, 1, 1, speed=speed)

    def backward(self, speed=None):
        self.set_wheels(-1, -1, -1, -1, speed=speed)

    def strafe_left(self, speed=None):
        self.set_wheels(-1, 1, 1, -1, speed=speed or self.strafe_speed)

    def strafe_right(self, speed=None):
        self.set_wheels(1, -1, -1, 1, speed=speed or self.strafe_speed)

    def rotate_left(self, speed=None):
        self.set_wheels(-1, 1, -1, 1, speed=speed)

    def rotate_right(self, speed=None):
        self.set_wheels(1, -1, 1, -1, speed=speed)

    # -- ultrasonic ------------------------------------------------------

    def get_distance(self, sensor="front"):
        # Returns distance in cm from one sensor ("front", "right" or "left"),
        # or None if it timed out
        trig, echo = SENSORS[sensor]
        try:
            GPIO.output(trig, GPIO.HIGH)
            time.sleep(0.00001)
            GPIO.output(trig, GPIO.LOW)

            pulse_start = time.time()
            timeout = pulse_start + 0.04
            while GPIO.input(echo) == GPIO.LOW:
                pulse_start = time.time()
                if pulse_start > timeout:
                    return None

            pulse_end = pulse_start
            timeout = time.time() + 0.04
            while GPIO.input(echo) == GPIO.HIGH:
                pulse_end = time.time()
                if pulse_end > timeout:
                    return None

            return (pulse_end - pulse_start) * 34300 / 2
        except Exception as e:
            print(f"Ultrasonic Read Error ({sensor}): {e}")
            return None

    def get_distances(self):
        # All three sensors, one after another: {"front": cm, "right": cm, "left": cm}
        # (a value is None when that sensor timed out). Takes about 0.1 s.
        out = {}
        for name in SENSORS:
            out[name] = self.get_distance(name)
            time.sleep(SENSOR_GAP_S)
        return out

    # -- cleanup -----------------------------------------------------------

    def cleanup(self):
        self.stop()
        for pwm in self._pwm.values():
            pwm.stop()
        GPIO.cleanup()

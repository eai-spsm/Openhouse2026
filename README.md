# Openhouse 2026 — Maze Navigation Demo

Raspberry Pi 4 mecanum-drive robot built for the school open house: a visitor drives the robot by hand (WASD) through a maze, using the live readout of three ultrasonic sensors (front, left, right) as their only sense of "how close are the walls" to find their way out.

See [oph/wiring.md](oph/wiring.md) for the current pin-by-pin wiring and [docs/CALIBRATION_REPORT.md](docs/CALIBRATION_REPORT.md) for the wheel-direction/trim tuning history.

## The game

A visitor sits at the keyboard (SSH'd into the Pi, or a terminal on it directly) and drives the robot through a physical maze using WASD + rotate keys. There's no camera, no autonomous driving, no scoring logic — the robot just reports its live ultrasonic distance reading (and tracked position/heading) on screen, and the visitor has to use those three numbers to feel their way out without bumping the walls. Run it with:

```bash
python3 main.py
```

`default_control.py` is the same keyboard control without the ultrasonic readout — useful for wiring/calibration testing when you don't need the maze-game framing.

## Hardware

- Raspberry Pi 4
- 2x motor driver boards (L298N-style), one for each side
- 4x DC motors (2 left, 2 right)
- 3x HC-SR04 ultrasonic distance sensors: 1 front, 2 right, 3 left
- 2S lithium-ion battery pack

Orientation: battery = North (front), Raspberry Pi = South (back).

## Wiring

See [oph/wiring.md](oph/wiring.md) for the authoritative BCM pin list (kept in sync with `movement/movement.py`). Summary:

| Signal | BCM Pin |
| --- | --- |
| L motor ENA | 21 |
| L motor ENB | 20 |
| L motor IN1 | 16 |
| L motor IN2 | 12 |
| L motor IN3 | 1 |
| L motor IN4 | 7 |
| R motor ENA | 8 |
| R motor ENB | 25 |
| R motor IN1 | 24 |
| R motor IN2 | 23 |
| R motor IN3 | 18 |
| R motor IN4 | 15 |
| Ultrasonic 1 (front) TRIG | 10 |
| Ultrasonic 1 (front) ECHO | 9 |
| Ultrasonic 2 (right) TRIG | 2 |
| Ultrasonic 2 (right) ECHO | 3 |
| Ultrasonic 3 (left) TRIG | 27 |
| Ultrasonic 3 (left) ECHO | 17 |

The three sensors share one 5V wire (header pin 2, split three ways) and use separate ground pins (9, 14 and 20). GPIO 2 and 3 are the I2C pins, so keep I2C off, and see [oph/wiring.md](oph/wiring.md) for the ECHO divider values.

## Software setup

1. Flash Raspberry Pi OS and enable SSH as needed.
2. Install dependencies:
   ```bash
   sudo apt update
   sudo apt install python3-pip
   pip3 install RPi.GPIO
   ```
3. Copy this repo onto the Pi.

## Layout

```
openhouse/
├── main.py                 # the open house game: keyboard control + live ultrasonic readout
├── default_control.py       # keyboard control without ultrasonic readout (wiring/calibration)
├── movement/
│   ├── __init__.py
│   └── movement.py          # MecanumDrive class - all motor/GPIO logic + soft-start ramp
├── guidance/
│   ├── __init__.py
│   ├── navigator.py         # Navigator - dead-reckoning (x, y, heading) estimate
│   └── guided_drive.py      # GuidedDrive - MecanumDrive + Navigator combined
├── oph/
│   └── wiring.md            # authoritative pin wiring + wheel-direction test notes
└── docs/
    ├── CALIBRATION_REPORT.md
    ├── PERCEPTION_PLAN.md    # historical - from an earlier, dropped camera-perception version
    └── กติกาการแข่งขันหุ่นยนต์แตะบอล.md / .pdf   # competition rules (from the source project this was forked from)
```

- **`movement/`** — the `MecanumDrive` class: all motor pin setup, calibration constants (`WHEEL_INVERT`, `WHEEL_TRIM`, speeds), and movement methods (`forward`, `backward`, `strafe_left/right`, `rotate_left/right`, `stop`, `test_wheel`, `get_distance`). Every movement method takes an optional `speed=` to override the default duty cycle for that call. **Soft-start**: `set_wheels()` tracks each wheel's last commanded direction and, whenever a wheel is starting from stopped or reversing, ramps its duty cycle up over `SOFT_START_STEPS` steps (~150ms) instead of jumping straight to it — tapers the motor's inrush current, which was enough to brown out the shared battery rail on this robot's shared-pack power setup. A wheel already spinning the same direction just gets its duty updated instantly, so this doesn't add latency to normal continuous driving.
- **`guidance/`** — position/heading tracking. `Navigator` is pure dead-reckoning math (no GPIO, starts at `(0, 0)` facing heading `0`, X = right of start, Y = ahead of start, heading in degrees clockwise). `GuidedDrive` wraps `MecanumDrive` + `Navigator` so calling a movement method (`forward()`, `rotate_right()`, etc.) both drives the motors and updates the estimated pose — call `.pose()` any time to get `(x_cm, y_cm, heading_deg)`. **No wheel encoders on this robot**, so this is open-loop and drifts (wheel slip, uneven floor, approximate speed constants) — good for "roughly where am I", not precision navigation.
- **`main.py`** — the open house maze game: reads WASD/etc. from the terminal, drives via `GuidedDrive`, and continuously prints the three live ultrasonic distances (`get_distances()`: F front, L left, R right) alongside tracked position/heading — these numbers are the visitor's only real feedback for finding their way through the maze.
- **`default_control.py`** — the same keyboard control loop without the ultrasonic readout, kept for wiring/calibration testing.

## Running

- `python3 main.py` — the open house game (keyboard control + live ultrasonic distance)
- `python3 default_control.py` — manual keyboard control without the distance readout

## Controls

The current tracked position/heading (and, in `main.py`, the live ultrasonic distance) is always shown on one updating status line — no key needed to see it. A drive timer also starts automatically on the first movement command (W/S/A/D/Q/E/B), pauses while HALTed, resumes when un-HALTed, and stops for good on quit (X or Ctrl+C) — total drive time is printed on exit.

| Key | Action |
| --- | --- |
| W | Drive forward |
| S | Drive backward |
| A | Strafe left |
| D | Strafe right |
| Q | Rotate left (CCW) |
| E | Rotate right (CW) |
| Space | Stop all wheels |
| 1 | Spin front-left wheel alone (calibration) |
| 2 | Spin front-right wheel alone (calibration) |
| 3 | Spin rear-left wheel alone (calibration) |
| 4 | Spin rear-right wheel alone (calibration) |
| B | About-face — turns exactly 180° from current heading (tracked value, not just "close enough") |
| T | Turn by a typed angle (prompts for degrees; + = right/CW, - = left/CCW) |
| R | Reset tracked position to (0, 0), heading 0 |
| + / - | Adjust speed by 5 (clamped 20-100) |
| H | HALT — stops and locks out every other key until H is pressed again (X still works) |
| X | Quit (also cleans up GPIO) |
| Ctrl+C | Quit (also cleans up GPIO) |

### Calibrating wheel direction

If W drives diagonally instead of straight, one wheel is physically wired backward (a motor lead or IN pair swapped). Since all four wheels spinning the same rotational direction always gives straight motion, a diagonal drift means one wheel isn't actually going the way the code thinks:

1. Jack the robot up (wheels off the ground) or watch it closely.
2. Press **1**, **2**, **3**, **4** one at a time to spin FL, FR, RL, RR in isolation.
3. Every wheel's roller pattern should push the robot generally forward when spun "forward" — find the one that pushes backward instead.
4. In `movement/movement.py`, flip that wheel's entry in `WHEEL_INVERT` and re-test with W. (Current state: FR and RR — the right-side wheels — are inverted; see `oph/wiring.md` for the test notes behind that.)

### Calibrating strafe (A/D)

Once W/S/Q/E drive straight and rotate cleanly, A/D can still drift at an angle or rotate slightly instead of going purely sideways — this is normal, since strafing needs much tighter matching between wheel speeds than straight driving does, and no two motors spin at exactly the same RPM at the same duty cycle. Fix it with `WHEEL_TRIM` (a per-wheel speed multiplier, default `1.0` for all four): press A, see which side the robot rotates toward, and slightly lower the trim (e.g. `0.95`) on the wheel(s) "winning" that rotation. Re-test and nudge again until A/D go straight sideways.

**Keep every wheel's effective duty cycle (`STRAFE_SPEED × WHEEL_TRIM`) inside roughly 45–60.** Below ~45 some motors don't have enough torque to move at all (a "dead zone"); above ~60 an electrical glitch (same-board channels interfering under the opposite-direction current strafing demands) tends to show up. Make small trim adjustments (±0.05–0.1) and retest each one.

**If A/D visibly reverses direction mid-hold** (spins one way then flips to the other while the key is still held down, not just an angled drift): this is not a code issue — the direction command sent to the wheels doesn't change while a key is held, so a live flip means something electrical is glitching. Strafing is the only command that drives both channels on the *same* driver board in opposite directions at once, and that combination can couple back-EMF/current-spike noise between channels on cheap L298N-style boards, occasionally flipping an H-bridge's state. Mitigation: `STRAFE_SPEED` already runs lower than straight-driving `SPEED` to cut current/back-EMF; a decoupling capacitor (100–470µF) across each board's motor power input and a solid common ground between the Pi and both driver boards help further.

## Power supply note

The Pi currently shares its power with the drive motors off the same lithium pack. Under load (any motor starting from a stop, or several reversing) that shared rail can sag enough to trip the Pi's own undervoltage detection, which can drop a Wi-Fi/SSH session. `movement/movement.py` soft-starts the motors to reduce the inrush spike, but the real fix is hardware: power the Pi from its own separate supply instead of drawing off the same pack the motors pull high current from.

import time

from guidance import GuidedDrive


def main():
    drive = GuidedDrive()
    print("Reading ultrasonic distance. Ctrl+C to stop.")
    try:
        while True:
            distance = drive.get_distance()
            dist_str = f"{distance:6.1f} cm" if distance is not None else "  ---  "
            print(f"\rdistance = {dist_str}   ", end="", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        drive.cleanup()


if __name__ == "__main__":
    main()

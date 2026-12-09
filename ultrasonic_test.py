import time

from guidance import GuidedDrive


def main():
    drive = GuidedDrive()
    print("Reading ultrasonic distance. Ctrl+C to stop.")
    try:
        while True:
            d = drive.get_distances()
            show = lambda v: f"{v:6.1f}" if v is not None else "   ---"
            print(f"\rfront = {show(d['front'])} cm   left = {show(d['left'])} cm   right = {show(d['right'])} cm   ", end="", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        drive.cleanup()


if __name__ == "__main__":
    main()

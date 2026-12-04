import subprocess
import sys
from pathlib import Path


def main():
    if not Path("data/world/indicators.json").exists():
        print("[1/3] Generating synthetic scam world...")
        subprocess.run([sys.executable, "generate_world.py"], check=True)

    print("[2/3] Running Part B B-cubed F1 evaluation...")
    subprocess.run([sys.executable, "evaluate.py"], check=True)

    print("[3/3] Generating Part C PDF & JSON case files...")
    subprocess.run([sys.executable, "case_file.py"], check=True)

    if "--cli" not in sys.argv:
        print("Launching interactive Streamlit UI...")
        subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"])


if __name__ == "__main__":
    main()

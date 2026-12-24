"""Download the pinned PaySim distribution into the ignored raw-data cache."""
import os
from pathlib import Path

import kagglehub


def main():
    cache = Path("data/raw/kagglehub-cache").resolve()
    os.environ["KAGGLEHUB_CACHE"] = str(cache)
    path = kagglehub.dataset_download("ealaxi/paysim1/versions/2")
    print(f"Path to dataset files: {path}")


if __name__ == "__main__":
    main()

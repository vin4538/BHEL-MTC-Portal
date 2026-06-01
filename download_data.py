"""
download_data.py - Fetch the AI4I 2020 Predictive Maintenance Dataset from UCI.
Saves locally as cnc_tool_wear.csv in the workspace root.
"""

import urllib.request
import os

UCI_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/00601/ai4i2020.csv"
OUTPUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cnc_tool_wear.csv")


def download():
    print(f"[INFO] Fetching dataset from UCI repository...")
    print(f"  URL: {UCI_URL}")
    try:
        urllib.request.urlretrieve(UCI_URL, OUTPUT_FILE)
        size_kb = os.path.getsize(OUTPUT_FILE) / 1024
        print(f"[OK]  Dataset saved to: {OUTPUT_FILE}  ({size_kb:.1f} KB)")
    except Exception as e:
        print(f"[ERROR] Download failed: {e}")
        raise


if __name__ == "__main__":
    download()

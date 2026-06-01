"""
train_model.py - Balanced CNC Predictive Maintenance Model Training Pipeline.

Improvements over v2:
  - Adds Power_kW   = (RPM * Torque) / 9550   (mechanical power proxy)
  - Adds Overstrain = Torque * Tool wear        (cumulative tool stress)
  - Retains Temp_Diff thermodynamic feature
  - Trains on 8 features with SMOTE balancing + automatic fallback
  - Saves cnc_model.joblib with the 8-feature configuration
"""

import os
import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, accuracy_score

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
CSV_PATH   = os.path.join(BASE_DIR, "cnc_tool_wear.csv")
MODEL_PATH = os.path.join(BASE_DIR, "cnc_model.joblib")

SENSOR_COLS = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]

FEATURES = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
    "Temp_Diff",    # thermodynamic delta
    "Power_kW",     # mechanical power proxy (RPM * Torque / 9550)
    "Overstrain",   # cumulative tool stress (Torque * Tool wear)
]

TARGET = "Machine failure"


def main():
    print("=" * 60)
    print("  BHEL CNC Predictive Maintenance — Balanced Model v2")
    print("=" * 60)

    # ------------------------------------------------------------------
    # 1. Load & strictly clean dataset types
    # ------------------------------------------------------------------
    print(f"\n[1/4] Loading dataset: {CSV_PATH}")
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"Dataset not found. Run download_data.py first.")

    df = pd.read_csv(CSV_PATH)
    df.columns = df.columns.str.strip()

    # Resolve target column name (UCI header varies between runs)
    target_col = None
    for candidate in ["Machine failure", "Machine Failure", "machine failure"]:
        if candidate in df.columns:
            target_col = candidate
            break
    if target_col is None:
        raise KeyError(f"Target column not found. Columns: {list(df.columns)}")

    print(f"      Rows: {len(df):,}   Target column: '{target_col}'")

    # Coerce sensor columns to numeric, drop unparseable rows
    for col in SENSOR_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Inject engineered physics features
    df["Temp_Diff"]  = df["Process temperature [K]"] - df["Air temperature [K]"]
    df["Power_kW"]   = (df["Rotational speed [rpm]"] * df["Torque [Nm]"]) / 9550
    df["Overstrain"] = df["Torque [Nm]"] * df["Tool wear [min]"]

    engineered = ["Temp_Diff", "Power_kW", "Overstrain"]
    df = df.dropna(subset=SENSOR_COLS + engineered + [target_col])
    print(f"      Rows after cleaning: {len(df):,}")

    X = df[FEATURES]
    y = df[target_col].astype(int)

    print(f"\n      Class distribution before balancing:")
    vc = y.value_counts().sort_index()
    print(f"        Healthy (0): {vc.get(0, 0):,}")
    print(f"        Failure (1): {vc.get(1, 0):,}")
    imbalance_ratio = vc.get(0, 1) / max(vc.get(1, 1), 1)
    print(f"        Imbalance ratio: {imbalance_ratio:.1f}:1")

    # ------------------------------------------------------------------
    # 2. Train / test split (stratified)
    # ------------------------------------------------------------------
    print("\n[2/4] Splitting 80/20 (stratified)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"      Train: {len(X_train):,}   Test: {len(X_test):,}")

    # ------------------------------------------------------------------
    # 3. Balanced over-sampling: SMOTE with mathematical fallback
    # ------------------------------------------------------------------
    print("\n[3/4] Applying class-balancing...")
    print("      Attempting SMOTE synthetic data generation...")
    try:
        from imblearn.over_sampling import SMOTE
        smote = SMOTE(random_state=42)
        X_train_res, y_train_res = smote.fit_resample(X_train, y_train)
        method = "SMOTE"
        print("      [OK] SMOTE applied successfully!")
    except Exception as e:
        print(f"      [!!] SMOTE unavailable: {e}")
        print("      Applying native mathematical over-sampling fallback...")
        from sklearn.utils import resample

        train_df   = pd.concat([X_train.reset_index(drop=True),
                                 y_train.reset_index(drop=True)], axis=1)
        healthy    = train_df[train_df[target_col] == 0]
        failures   = train_df[train_df[target_col] == 1]

        failures_up = resample(failures, replace=True,
                               n_samples=len(healthy), random_state=42)
        balanced_df = pd.concat([healthy, failures_up]).sample(
            frac=1, random_state=42)

        X_train_res = balanced_df[FEATURES]
        y_train_res = balanced_df[target_col]
        method = "Resample fallback"
        print("      [OK] Replacement over-sampling applied!")

    res_counts = pd.Series(y_train_res).value_counts().sort_index()
    print(f"      Balanced training set -> "
          f"Healthy: {res_counts.get(0,0):,}  |  Failure: {res_counts.get(1,0):,}")

    # ------------------------------------------------------------------
    # 4. Train balanced RandomForest
    # ------------------------------------------------------------------
    print(f"\n[4/4] Training RandomForestClassifier (100 trees, max_depth=15) "
          f"using {method}...")
    model = RandomForestClassifier(
        n_estimators=100, random_state=42, max_depth=15, n_jobs=-1
    )
    model.fit(X_train_res, y_train_res)

    y_pred = model.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print(f"      Accuracy : {acc * 100:.2f}%")
    print("\n      Classification Report:")
    print(classification_report(y_test, y_pred,
                                target_names=["Healthy", "Failure"]))

    # Persist
    joblib.dump(model, MODEL_PATH)
    size_kb = os.path.getsize(MODEL_PATH) / 1024
    print(f"      Saved balanced model -> {MODEL_PATH}  ({size_kb:.1f} KB)")
    print("\n" + "=" * 60)
    print(f"  Training complete using {method}.")
    print(f"  Model features ({len(FEATURES)}): {FEATURES}")
    print("=" * 60)


if __name__ == "__main__":
    main()

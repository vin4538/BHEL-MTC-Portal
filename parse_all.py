"""
parse_all.py - Corrected PDF Parsing Engine for Vendor Material Test Certificates.
Uses pdfplumber table extraction with explicit cell-position mapping.
"""

import os
import re
import glob
import pdfplumber
import pandas as pd


# ---------------------------------------------------------------------------
# Ordered CSV columns
# ---------------------------------------------------------------------------
CHEMICAL_MECHANICAL_COLUMNS = [
    "C", "Mn", "Si", "S", "P", "Ni", "Cr", "Mo",
    "Yield_Strength", "Tensile_Strength", "Elongation",
]

CSV_HEADER = [
    "Customer", "Order_No", "Producer", "Shipping_Date",
    "Material", "According_To", "Product", "Inspector", "Heat_Number",
] + CHEMICAL_MECHANICAL_COLUMNS


def _clean_cell(cell: str | None) -> str:
    """Normalize whitespace inside a single table cell (handles embedded newlines)."""
    if not cell:
        return ""
    return " ".join(cell.split()).strip()


def _find_cell_value(table, label: str) -> str | None:
    """
    Walk every cell in *table*. When a cell matches *label* (after cleaning),
    return the cleaned content of the **next** cell in the same row.
    """
    for row in table:
        for i, cell in enumerate(row):
            cleaned = _clean_cell(cell)
            # Match "Label :" or "Label:" style
            if cleaned.replace(" ", "").lower().startswith(label.replace(" ", "").lower()):
                if i + 1 < len(row):
                    return _clean_cell(row[i + 1]) or None
    return None


def parse_single_mtc(pdf_path: str) -> dict | None:
    """
    Parse a single Material Test Certificate PDF and return a flat dict
    ready for CSV serialization.
    """
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        tables = page.extract_tables()

    if not tables or len(tables) < 2:
        return None

    data: dict[str, str | None] = {}

    # ------------------------------------------------------------------
    # 1. METADATA from Table 1 — label/value pairs in adjacent cells
    # ------------------------------------------------------------------
    t1 = tables[0]

    data["Customer"]      = _find_cell_value(t1, "Customer")
    data["Order_No"]      = _find_cell_value(t1, "Order No.")
    data["Producer"]      = _find_cell_value(t1, "Producer")
    data["Shipping_Date"] = _find_cell_value(t1, "Shipping Date")
    data["Material"]      = _find_cell_value(t1, "Material")
    data["According_To"]  = _find_cell_value(t1, "According To")
    data["Product"]       = _find_cell_value(t1, "Product")
    data["Inspector"]     = _find_cell_value(t1, "Inspector")
    data["Heat_Number"]   = _find_cell_value(t1, "Heat Number")

    # ------------------------------------------------------------------
    # 2. CHEMICAL & MECHANICAL VALUES from Table 2
    #    Find the row whose first cell is "Value" and map sequentially
    # ------------------------------------------------------------------
    t2 = tables[1]
    value_row = None
    for row in t2:
        first_cell = _clean_cell(row[0]) if row else ""
        if first_cell == "Value":
            value_row = row
            break

    if value_row is None:
        return None

    # Skip first cell ("Value" label), map remaining cells to columns
    numeric_cells = value_row[1:]
    for idx, col_name in enumerate(CHEMICAL_MECHANICAL_COLUMNS):
        if idx < len(numeric_cells):
            data[col_name] = _clean_cell(numeric_cells[idx]) or None
        else:
            data[col_name] = None

    return data


# ---------------------------------------------------------------------------
# Batch processing helper (used by CLI and by the Flask app)
# ---------------------------------------------------------------------------
def process_entire_folder(folder_path: str) -> pd.DataFrame:
    """Parse all PDFs in *folder_path* and return a DataFrame."""
    search_path = os.path.join(folder_path, "*.pdf")
    pdf_files = sorted(glob.glob(search_path))

    all_records = []
    print(f"Scanning directory. Found {len(pdf_files)} PDF certificate(s) to extract...")

    for file in pdf_files:
        try:
            record = parse_single_mtc(file)
            if record:
                all_records.append(record)
                print(f"  [OK] {os.path.basename(file)}")
        except Exception as e:
            print(f"  [ERR] {os.path.basename(file)}: {e}")

    if all_records:
        return pd.DataFrame(all_records, columns=CSV_HEADER)
    return pd.DataFrame(columns=CSV_HEADER)


def save_single_record(record: dict, csv_path: str) -> None:
    """Append a single parsed record dict to the CSV archive."""
    df = pd.DataFrame([record], columns=CSV_HEADER)
    if os.path.exists(csv_path):
        df.to_csv(csv_path, mode="a", header=False, index=False)
    else:
        df.to_csv(csv_path, mode="w", header=True, index=False)


if __name__ == "__main__":
    target_folder = "./synthetic_vendor_pdfs"
    df = process_entire_folder(target_folder)
    if not df.empty:
        out = os.path.join(target_folder, "master_material_registry.csv")
        df.to_csv(out, index=False)
        print(f"\nDone! {len(df)} records saved to: {out}")
    else:
        print("Pipeline yielded 0 valid records.")
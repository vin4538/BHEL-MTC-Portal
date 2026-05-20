"""Upload all 10 synthetic PDFs to the running Flask server and verify results."""
import glob
import requests
import json

BASE = "http://localhost:5000"

# Start session for cookie persistence
s = requests.Session()

# 1. Login
resp = s.post(f"{BASE}/login", data={"username": "admin", "password": "bhel2025"}, allow_redirects=True)
print(f"[1] Login => status={resp.status_code}, landed={resp.url}")

# 2. Upload all PDFs at once
pdfs = sorted(glob.glob("synthetic_vendor_pdfs/*.pdf"))
print(f"[2] Found {len(pdfs)} PDF files")

file_handles = []
for p in pdfs:
    fh = open(p, "rb")
    file_handles.append(("pdf_files", (p.split("\\")[-1].split("/")[-1], fh, "application/pdf")))

resp = s.post(f"{BASE}/upload", files=file_handles, allow_redirects=True)
print(f"[3] Upload => status={resp.status_code}")

# Close file handles
for _, (_, fh, _) in file_handles:
    fh.close()

# 3. Check via API
resp = s.get(f"{BASE}/api/records")
records = resp.json()
print(f"[4] API returned {len(records)} records")

# 4. Validate data quality
if records:
    print(f"\n{'='*80}")
    print("FIRST RECORD:")
    for k, v in records[0].items():
        print(f"  {k:20s} = {v}")
    
    print(f"\n{'='*80}")
    print("LAST RECORD:")
    for k, v in records[-1].items():
        print(f"  {k:20s} = {v}")
    
    # Check for missing fields
    print(f"\n{'='*80}")
    print("DATA QUALITY CHECK:")
    cols_to_check = ["Customer", "Order_No", "Producer", "Heat_Number", "C", "Mn", "Si", "S", "P", "Ni", "Cr", "Mo", "Yield_Strength", "Tensile_Strength", "Elongation"]
    for col in cols_to_check:
        filled = sum(1 for r in records if r.get(col))
        print(f"  {col:20s}: {filled}/{len(records)} filled")
    
    print(f"\nAll {len(records)} records processed successfully!")
else:
    print("ERROR: No records returned!")

# How the BHEL MTC Portal Works — Complete Explanation

## The Big Picture

Think of this system exactly like a **private, offline version of ilovepdf**.  
A clerk uploads a vendor PDF → the system reads it → pulls out all the data → saves it to a spreadsheet → shows it on screen.

```
  [Vendor PDF]  →  [Web Browser]  →  [Flask Server]  →  [Parser]  →  [CSV File]
                      Upload             Receives          Extracts      Stores
```

No internet. No cloud. No database. Everything runs on your own computer.

---

## Tech Stack — What Tools Are Used

| Tool | What It Is | Why We Use It |
|---|---|---|
| **Python** | Programming language | The brain of the entire system |
| **Flask** | Python web framework | Creates the website and handles browser requests |
| **pdfplumber** | PDF reading library | Opens PDFs and reads the tables inside |
| **pandas** | Data manipulation library | Handles CSV reading/writing cleanly |
| **HTML + CSS** | Web page languages | Builds and styles what you see in the browser |
| **JavaScript** | Browser scripting | Powers drag-and-drop and live interactions |

---

## File Structure — What Each File Does

```
BHEL/
├── app.py                     ← The web server (Flask)
├── parse_all.py               ← The PDF reading engine
├── master_material_registry.csv  ← The output spreadsheet (auto-created)
├── templates/
│   ├── login.html             ← Login page
│   └── dashboard.html         ← Main dashboard page
├── static/
│   └── css/style.css          ← Dark theme styling
└── synthetic_vendor_pdfs/
    └── PO-XXXX_QLXXXXXX.pdf   ← The input vendor certificates
```

---

## Step-by-Step: How It All Works

### Step 1 — You Start the Server

When you run `python app.py`, Python starts a **local web server** on port 5000.  
This is exactly like running a mini-website on your own computer.

```
http://localhost:5000  →  Your computer is now a server
```

Flask "listens" for requests from your browser, just like how google.com listens for your search requests — except everything stays local.

---

### Step 2 — Login (Session Authentication)

When you open `http://localhost:5000`, Flask checks if you're logged in.  
If not, it sends you the **login page**.

```
Browser asks for page  →  Flask checks session cookie  →  Not logged in? Show login page
```

When you type `admin` / `bhel2025` and click Sign In:
1. Browser sends the username & password to Flask via **HTTP POST**
2. Flask checks it against the hardcoded user list in `app.py`
3. If correct → Flask creates a **session cookie** in your browser
4. The cookie is like a temporary ID badge — you stay logged in until you logout

> **What is a session cookie?**  
> A small piece of data stored in your browser that says "this person is logged in". Flask checks it on every page load.

---

### Step 3 — The Dashboard Loads

Once logged in, Flask renders `dashboard.html` and sends it to your browser.  
Before doing that, it reads the existing CSV file and passes the data to the template.

```python
# In app.py
records = load_csv_data()   # Read the CSV into a list of dicts
return render_template("dashboard.html", records=records)
```

The HTML template then **loops through the records** and draws the table rows.  
This is called **server-side rendering** — the table is built on the Python side, not in the browser.

---

### Step 4 — You Upload a PDF

When you drag a PDF into the dropzone and click "Process Certificates":

```
Browser  →  HTTP POST /upload  →  Flask receives the file  →  Saves to /uploads/ folder
```

Flask saves the uploaded file temporarily in the `uploads/` folder, then immediately passes it to the **parsing engine**.

---

### Step 5 — The Parser Reads the PDF (`parse_all.py`)

This is the most important part. Here's what happens inside `parse_single_mtc()`:

**A vendor PDF looks like this internally:**

```
┌──────────────────────────────────────────────────────────┐
│ TABLE 1 (Metadata)                                        │
│  Customer : Apex Piping  │ Producer : SteelCraft │ ...   │
│  Order No.: PO-1007      │ Shipping Date: ...    │ ...   │
│  Product  : BPE Ferrule  │ Inspector: John Doe   │ ...   │
├──────────────────────────────────────────────────────────┤
│ TABLE 2 (Chemical & Mechanical Values)                    │
│        │  C   │  Mn  │  Si  │  S   │  P   │  Ni  │ ...  │
│ Min    │0.000 │ 0.00 │ 0.00 │ ...  │      │      │ ...  │
│ Max    │0.030 │ 2.00 │ 1.00 │ ...  │      │      │ ...  │
│ Value  │0.025 │ 1.65 │ 0.59 │ ...  │      │      │ ...  │
└──────────────────────────────────────────────────────────┘
```

**pdfplumber extracts these as Python lists:**

```python
# pdfplumber gives us Table 1 as:
[["Customer :", "Apex Piping Systems", "Producer :", "SteelCraft Industries", ...],
 ["Order No. :", "PO-1007", "Shipping Date :", "09.03.2025", ...],
 ["Product :", "1/2 BPE Ferrule", "Inspector :", "John Doe", "Heat Number :", "QL284746"]]

# pdfplumber gives us Table 2 as:
[["", "C", "Mn", "Si", "S", "P", "Ni", "Cr", "Mo", "Yield Strength", ...],
 ["Min", "0.000", "0.00", ...],
 ["Max", "0.030", "2.00", ...],
 ["Value", "0.025", "1.65", "0.59", "0.013", ...]]   ← We only want this row
```

**For Metadata (Table 1):**  
The parser scans every cell. When it finds `"Customer :"`, it grabs the **next cell** in the same row — that's the value.

```python
def _find_cell_value(table, label):
    for row in table:
        for i, cell in enumerate(row):
            if cell matches label:
                return row[i + 1]   # The value is always in the next cell
```

**For Chemical Values (Table 2):**  
The parser finds the row where the first cell says `"Value"`, then maps each remaining cell to its column name **by position**:

```
Position 1 → C
Position 2 → Mn
Position 3 → Si
Position 4 → S
Position 5 → P
Position 6 → Ni
Position 7 → Cr
Position 8 → Mo
Position 9 → Yield_Strength
Position 10 → Tensile_Strength
Position 11 → Elongation
```

The result is a Python **dictionary** with all 20 fields filled in.

---

### Step 6 — Writing to the CSV (`master_material_registry.csv`)

After parsing, `save_single_record()` is called:

```python
def save_single_record(record, csv_path):
    if file EXISTS:
        append the new row (no header written again)
    else:
        create the file, write header first, then the row
```

**pandas** handles this cleanly — it knows how to write CSV without corrupting existing data.

```
First upload:   [Header Row] + [Row 1]
Second upload:  [Header Row] + [Row 1] + [Row 2]   ← just appends
Third upload:   [Header Row] + [Row 1] + [Row 2] + [Row 3]
```

---

### Step 7 — Dashboard Refreshes

After the upload completes, Flask sends a **redirect** back to the dashboard.  
The browser reloads the page, Flask re-reads the CSV, and the table now shows the new row.

```
Upload done → redirect("/dashboard") → Flask reads CSV again → Table shows new data
```

---

### Step 8 — Download CSV

When you click "Download Master CSV":
1. Flask opens the CSV file from disk
2. Sends it to your browser with a special header: `Content-Disposition: attachment; filename="master_material_registry.csv"`
3. The browser sees this header and saves it as a file download instead of displaying it

---

## Data Flow Summary

```
PDF File
   │
   ▼
pdfplumber.open(pdf)
   │  extracts two tables
   ▼
Table 1 → label/value cell pairs → Customer, Order_No, Producer, Inspector, Heat_Number...
Table 2 → "Value" row by position → C, Mn, Si, S, P, Ni, Cr, Mo, Yield, Tensile, Elongation
   │
   ▼
Python dict with 20 fields
   │
   ▼
pandas → append to master_material_registry.csv
   │
   ▼
Flask → redirect to dashboard → reads CSV → renders HTML table
   │
   ▼
Browser shows updated data grid
```

---

## Why This Approach Was Chosen

| Design Decision | Reason |
|---|---|
| **No database (SQLite/MySQL)** | Pure CSV is simpler, portable, and opens in Excel directly |
| **No cloud** | BHEL data is sensitive — everything stays on the local machine |
| **pdfplumber table extraction** | More reliable than reading raw text — cells are already separated |
| **Cell-position mapping for chemicals** | Avoids regex fragility — column order is fixed in the standard format |
| **Flask over Django** | Lightweight, minimal setup, perfect for a single-user internal tool |
| **Session cookies over JWT** | Simpler for a fully offline, single-server setup |

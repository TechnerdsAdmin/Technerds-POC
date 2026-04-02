import sqlite3, os

# Works from any folder — finds DB relative to this script
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", "autotestai.db")
print(f"DB path: {db_path}")

if not os.path.exists(db_path):
    print("ERROR: DB not found. Run app.py once first.")
    exit(1)

conn = sqlite3.connect(db_path)

needed = {
    "screen_type":       "TEXT DEFAULT ''",
    "bug_report_path":   "TEXT DEFAULT ''",
    "total_pages":       "INTEGER DEFAULT 1",
    "selected_page_idx": "INTEGER DEFAULT 0",
    "error_detail":      "TEXT DEFAULT ''",
}

cols = [r[1] for r in conn.execute("PRAGMA table_info(runs)").fetchall()]
print(f"Existing columns: {cols}")

for col, dtype in needed.items():
    if col not in cols:
        conn.execute(f"ALTER TABLE runs ADD COLUMN {col} {dtype}")
        print(f"  ADDED: {col}")
    else:
        print(f"  EXISTS: {col}")

conn.commit()
conn.close()
print("\nDone! All columns added. Now run: python app.py")

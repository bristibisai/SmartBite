"""Creates the smartbite database from schema.sql. Warning: resets existing data."""
import mysql.connector
from config import DB

conn = mysql.connector.connect(host=DB["host"], user=DB["user"], password=DB["password"])
cur = conn.cursor()
delim, buf = ";", []
for line in open("schema.sql", encoding="utf-8"):
    s = line.strip()
    if not s or s.startswith("--"):
        continue
    if s.startswith("DELIMITER"):
        delim = s.split()[1]
        continue
    buf.append(line)
    if s.endswith(delim):
        cur.execute("".join(buf).strip()[:-len(delim)])
        if cur.with_rows:
            cur.fetchall()
        buf = []
conn.commit()
print("Database ready. Now run: python app.py")

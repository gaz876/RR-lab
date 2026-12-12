"""Verify the actual fixed report query against SQLite ring data."""
import sqlite3,pathlib,re
root=pathlib.Path(__file__).resolve().parent
db=sqlite3.connect(":memory:")
db.executescript((root/"schema.sql").read_text())
stmt=re.search(r'export const SELECT="([^"]+)";',(root/"report.mjs").read_text())[1]
end=30000000
for m in (end-10080,end-1441,end-1440,end-61,end-60,end-1):
    db.execute("INSERT INTO rr_v3_minute_ring VALUES(?,?,?)",(m%10080,m,"{}"))
for span,expected in [(60,[end-60,end-1]),(1440,[end-1440,end-61,end-60,end-1]),(10080,[end-10080,end-1441,end-1440,end-61,end-60,end-1])]:
    assert [r[0] for r in db.execute(stmt,(end-span,end))]==expected
# A clock-ahead row cannot enter a completed report window.
db.execute("DELETE FROM rr_v3_minute_ring WHERE slot=?",(end%10080,))
db.execute("INSERT INTO rr_v3_minute_ring VALUES(?,?,?)",(end%10080,end,"{}"))
assert all(m<end for m,p in db.execute(stmt,(end-10080,end)))
print("RR fixed report SQL window and chronological order PASS")

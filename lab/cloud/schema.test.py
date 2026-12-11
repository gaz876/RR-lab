"""Actual SQLite constraints and conditional overwrite, without D1 deployment."""
import sqlite3,pathlib,re
root=pathlib.Path(__file__).resolve().parent
db=sqlite3.connect(":memory:")
db.executescript((root/"schema.sql").read_text())
stmt=re.search(r'export const INSERT="([^"]+)";',(root/"receiver.mjs").read_text())[1]
m=30000000
for n,p,expected in [(m,"{}",1),(m,"[]",0),(m+10080,"[]",1),(m,"{}",0)]:
    result=db.execute(stmt,(n%10080,n,p))
    assert result.rowcount==expected
assert db.execute("SELECT minute,payload FROM rr_v3_minute_ring").fetchall()==[(m+10080,"[]")]
for args in [(10080,m,"{}"),(m%10080,m,"x"*2049)]:
    try:db.execute(stmt,args)
    except sqlite3.IntegrityError:pass
    else:raise AssertionError("constraint not enforced")
print("RR v3 SQLite bounded slot and monotonic overwrite PASS")

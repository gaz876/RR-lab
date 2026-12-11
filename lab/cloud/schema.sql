-- Lab candidate only. No migration of existing tables, no deployment.
CREATE TABLE IF NOT EXISTS rr_v3_minute_ring (
 slot INTEGER PRIMARY KEY CHECK(slot>=0 AND slot<10080),
 minute INTEGER NOT NULL CHECK(minute>0 AND minute<=100000000 AND slot=minute%10080),
 payload TEXT NOT NULL CHECK(length(CAST(payload AS BLOB)) BETWEEN 1 AND 2048)
);

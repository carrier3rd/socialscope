"""Which sub-cluster table the wave programs read (design 9.6, "Sub clusters, version 2", "Result and adoption").

Version 2 passed acceptance checks A1-A5 on September 2026 and was adopted by a dated owner decision (Dec 2 2026).
The table is pinned by the sha256 of its bytes: wv_clusters.load_frozen accepts a version 2 table only if its bytes
hash to this value. (The pin cannot live in cluster2_constants.py: the table carries that module's hash in its stamp,
so the two hashes would depend on each other.) Data only; changing it needs a new dated owner decision.
"""
V2_TABLE_SHA256 = "844d4f750df594bf70e8ed6eab1980e1541810409759616685d0dbf5bee0d8ce"

"""Local dashboard benchmark. No user database or network access."""
import json
import sqlite3
import statistics
import time
import tracemalloc
from backend.agentpulse.store import SCHEMA, now
from backend.agentpulse.read import dataset

conn = sqlite3.connect(':memory:')
conn.row_factory = sqlite3.Row
conn.executescript(SCHEMA)
stamp=now()
conn.execute("insert into agents values ('worker','Worker','External agent')")
conn.executemany("insert into workflows values (?,?,'external','external',?,'success',null,null)",
                 [(str(i),'Run '+str(i),stamp) for i in range(1000)])
conn.executemany("insert into executions values (?,?,?,null,'worker','success',?,?,10,2,3,0.005,null,?,?,'external')",
                 ((str(i//5),str(i),str(i//5),stamp,stamp,'x'*2048,'y'*2048) for i in range(5000)))
def run():
    report=dataset(conn,'external',60)
    assert report['metrics']['total']==5000 and report['metrics']['tokens']==25000
    assert len(report['workflows'])==1000 and abs(report['metrics']['cost']-25)<.001
    return len(json.dumps(report))
run()
times=[]
for _ in range(7):
    start=time.perf_counter()
    size=run()
    times.append((time.perf_counter()-start)*1000)
tracemalloc.start()
run()
print('Dashboard 5000 spans / 1000 workflows, median ms',round(statistics.median(times),2),
      'peak Python bytes',tracemalloc.get_traced_memory()[1],'JSON bytes',size)

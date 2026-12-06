#!/usr/bin/env python3
import sys,time,statistics,urllib.request,concurrent.futures
url=sys.argv[1]
workers=int(sys.argv[2])
requests=int(sys.argv[3])
def get(_):
    start=time.perf_counter()
    try:
        with urllib.request.urlopen(url,timeout=15) as r:
            r.read()
            return (time.perf_counter()-start)*1000,r.status==200
    except Exception:
        return (time.perf_counter()-start)*1000,False
start=time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
    results=list(pool.map(get,range(requests)))
duration=time.perf_counter()-start
latencies=sorted(x[0] for x in results)
ok=sum(x[1] for x in results)
print(f"concurrencia={workers} peticiones={requests} OK={ok} errores={requests-ok} RPS={requests/duration:.2f} p50={statistics.median(latencies):.2f}ms p95={latencies[max(0,(95*len(latencies)+99)//100-1)]:.2f}ms")
sys.exit(0 if ok==requests else 1)

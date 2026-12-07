#!/usr/bin/env python3
"""Poll an HF job until it ends; write status + tail of logs to <logdir>/<job_id>.status/.log."""
import os, sys, time
sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.huggingface/bin"))
from hfapi import api

jid, logdir = sys.argv[1], sys.argv[2]
os.makedirs(logdir, exist_ok=True)
a = api()
t0 = time.time()
while True:
    try:
        j = a.inspect_job(job_id=jid)
        st = j.status.stage
        open(os.path.join(logdir, jid + ".status"), "w").write(f"{time.strftime('%H:%M:%S')} {st} {j.status.message} elapsed={time.time()-t0:.0f}s\n")
        if st in ("COMPLETED", "ERROR", "CANCELED", "DELETED"):
            break
    except Exception as e:
        open(os.path.join(logdir, jid + ".status"), "a").write(f"poll error {e}\n")
    time.sleep(30)
try:
    logs = "".join(a.fetch_job_logs(job_id=jid))
    open(os.path.join(logdir, jid + ".log"), "w").write(logs)
except Exception as e:
    open(os.path.join(logdir, jid + ".log"), "w").write(f"log fetch error {e}\n")
print("ended", st)

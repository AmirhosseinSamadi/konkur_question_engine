"""Sample process RSS/CPU and device-wide NVIDIA telemetry outside the inference process."""
import argparse,csv,json,os,platform,subprocess,sys,threading,time
from collections import defaultdict
from pathlib import Path
import psutil
r=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("--output",required=True,type=Path)
p.add_argument("--device",default="cuda",choices=["cpu","cuda"])
a=p.parse_args()
out=a.output.resolve()
if out.exists():raise SystemExit("Use a new output directory")
log=out.with_suffix(".log")
flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
g=[]
gpu=subprocess.Popen(["nvidia-smi","--query-gpu=memory.used,utilization.gpu","--format=csv,noheader,nounits","-lms","400"],
 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,creationflags=flags)
def gpu_sample():
    for line in gpu.stdout:
        try:
            mem,util=(int(v.strip()) for v in line.split(","))
            g.append((time.time(),mem,util))
        except ValueError:continue
thread=threading.Thread(target=gpu_sample,daemon=True);thread.start()
rows=[]
try:
    with log.open("x",encoding="utf8") as stream:
        run=subprocess.Popen([sys.executable,"-B",str(r/"infer.py"),"--output",str(out),"--device",a.device],
               stdout=stream,stderr=subprocess.STDOUT)
        proc=None
        while run.poll() is None:
            try:
                if proc is None:
                    pid_file=out/"worker.pid"
                    if not pid_file.exists() or not (pid_text:=pid_file.read_text().strip()):
                        time.sleep(.05)
                        continue
                    proc=psutil.Process(int(pid_text))
                m=proc.memory_info();cpu=proc.cpu_times()
                rows.append((time.time(),m.rss,getattr(m,"peak_wset",m.rss),cpu.user+cpu.system,psutil.virtual_memory().available))
            except psutil.NoSuchProcess:break
            time.sleep(.25)
        status=run.wait()
finally:
    gpu.terminate();gpu.wait();thread.join(2)
if not out.is_dir():raise SystemExit(status or 1)
with (out/"resource-samples.csv").open("w",newline="") as f:
    w=csv.writer(f);w.writerow(["unix_time","rss_bytes","lifetime_peak_wset_bytes","process_cpu_seconds","system_available_bytes"]);w.writerows(rows)
with (out/"gpu-samples.csv").open("w",newline="") as f:
    w=csv.writer(f);w.writerow(["unix_time","device_used_MiB","gpu_util_percent"]);w.writerows(g)
events=[json.loads(s) for s in (out/"phases.jsonl").read_text().splitlines()]
events.append({"stage":"exit","epoch":time.time()})
metrics={}
for e,n in zip(events,events[1:]):
    cpu=[v for v in rows if e["epoch"]<=v[0]<n["epoch"]]
    samples=[v for v in g if e["epoch"]<=v[0]<n["epoch"]]
    metrics[e["stage"]]={
      "sampled_peak_process_rss_bytes":max((v[1] for v in cpu),default=None),
      "min_system_available_bytes":min((v[4] for v in cpu),default=None),
      "mean_process_cpu_percent_of_machine":round(100*(cpu[-1][3]-cpu[0][3])/max(.001,cpu[-1][0]-cpu[0][0])/psutil.cpu_count(),2) if len(cpu)>1 else None,
      "mean_device_gpu_percent":round(sum(v[2] for v in samples)/len(samples),2) if samples else None,
      "peak_device_gpu_percent":max((v[2] for v in samples),default=None),
      "peak_device_vram_MiB":max((v[1] for v in samples),default=None)}
(out/"resources.json").write_text(json.dumps({"exit":status,"worker_pid":proc.pid,"worker_samples":len(rows),"cpu_logical":psutil.cpu_count(),"cpu":platform.processor(),
  "ram_bytes":psutil.virtual_memory().total,"peak_process_wset_bytes":max(v[2] for v in rows),
  "peak_device_vram_MiB":max((v[1] for v in g),default=None),"stages":metrics},indent=2))
raise SystemExit(status)

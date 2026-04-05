#!/usr/bin/env python3
“””
LLM Benchmark Server
Exposes system stats and LLM performance metrics via a local API.
Run with: python3 server.py
“””

import psutil
import platform
import time
import json
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import subprocess
import os

# ── Config ────────────────────────────────────────────────────────────────────

PORT = 5555
OLLAMA_URL = “http://localhost:11434”
MLX_URL = “http://localhost:8080”  # mlx_lm.server default port

# ── Benchmark state ───────────────────────────────────────────────────────────

benchmark_state = {
“running”: False,
“tokens”: 0,
“tokens_per_sec”: 0,
“elapsed”: 0,
“response”: “”,
“model”: “”,
“backend”: “”,
“error”: None,
“prompt”: “”,
“start_time”: None,
}

def get_chip_name():
“”“Get Apple Silicon chip name on Mac.”””
try:
result = subprocess.run(
[“sysctl”, “-n”, “machdep.cpu.brand_string”],
capture_output=True, text=True
)
name = result.stdout.strip()
if name:
return name
# Try system_profiler for Apple Silicon
result = subprocess.run(
[“sysctl”, “-n”, “hw.model”],
capture_output=True, text=True
)
return result.stdout.strip() or platform.processor() or “Unknown”
except:
return platform.processor() or “Unknown”

def get_system_info():
“”“Collect static system information.”””
mem = psutil.virtual_memory()
disk = psutil.disk_usage(’/’)

```
# Network interfaces
net_if = psutil.net_if_addrs()
ip = "Unknown"
for iface, addrs in net_if.items():
    if iface.startswith(('en', 'eth', 'wlan')):
        for addr in addrs:
            if addr.family == 2:  # AF_INET
                ip = addr.address
                break

return {
    "chip": get_chip_name(),
    "os": f"{platform.system()} {platform.release()}",
    "python": platform.python_version(),
    "cpu_cores": psutil.cpu_count(logical=False),
    "cpu_threads": psutil.cpu_count(logical=True),
    "ram_total_gb": round(mem.total / (1024**3), 1),
    "disk_total_gb": round(disk.total / (1024**3), 1),
    "hostname": platform.node(),
    "ip": ip,
    "arch": platform.machine(),
}
```

def get_live_stats():
“”“Collect live system metrics.”””
mem = psutil.virtual_memory()
cpu = psutil.cpu_percent(interval=0.1)
disk = psutil.disk_usage(’/’)

```
# Network throughput
net1 = psutil.net_io_counters()
time.sleep(0.1)
net2 = psutil.net_io_counters()
net_sent = round((net2.bytes_sent - net1.bytes_sent) / 1024 / 0.1, 1)
net_recv = round((net2.bytes_recv - net1.bytes_recv) / 1024 / 0.1, 1)

# Disk IO
try:
    disk1 = psutil.disk_io_counters()
    time.sleep(0.05)
    disk2 = psutil.disk_io_counters()
    disk_read = round((disk2.read_bytes - disk1.read_bytes) / 1024 / 0.05, 1) if disk1 else 0
    disk_write = round((disk2.write_bytes - disk1.write_bytes) / 1024 / 0.05, 1) if disk1 else 0
except:
    disk_read = disk_write = 0

return {
    "cpu_percent": cpu,
    "cpu_freq_mhz": round(psutil.cpu_freq().current) if psutil.cpu_freq() else 0,
    "ram_used_gb": round(mem.used / (1024**3), 2),
    "ram_total_gb": round(mem.total / (1024**3), 1),
    "ram_percent": mem.percent,
    "ram_available_gb": round(mem.available / (1024**3), 2),
    "disk_used_gb": round(disk.used / (1024**3), 1),
    "disk_percent": disk.percent,
    "disk_read_kbs": disk_read,
    "disk_write_kbs": disk_write,
    "net_sent_kbs": net_sent,
    "net_recv_kbs": net_recv,
    "load_avg": list(os.getloadavg()) if hasattr(os, 'getloadavg') else [0, 0, 0],
    "benchmark": dict(benchmark_state),
}
```

def get_available_models():
“”“Get models from Ollama.”””
models = []
try:
r = requests.get(f”{OLLAMA_URL}/api/tags”, timeout=2)
if r.ok:
for m in r.json().get(“models”, []):
models.append({“name”: m[“name”], “backend”: “ollama”, “size”: m.get(“size”, 0)})
except:
pass

```
# Check MLX server
try:
    r = requests.get(f"{MLX_URL}/v1/models", timeout=2)
    if r.ok:
        for m in r.json().get("data", []):
            models.append({"name": m["id"], "backend": "mlx", "size": 0})
except:
    pass

return models
```

def run_benchmark(model, backend, prompt):
“”“Run LLM benchmark in background thread.”””
global benchmark_state
benchmark_state.update({
“running”: True,
“tokens”: 0,
“tokens_per_sec”: 0,
“elapsed”: 0,
“response”: “”,
“model”: model,
“backend”: backend,
“error”: None,
“prompt”: prompt,
“start_time”: time.time(),
})

```
try:
    start = time.time()
    token_count = 0
    full_response = ""

    if backend == "ollama":
        url = f"{OLLAMA_URL}/api/generate"
        payload = {"model": model, "prompt": prompt, "stream": True}
        with requests.post(url, json=payload, stream=True, timeout=120) as r:
            for line in r.iter_lines():
                if line:
                    data = json.loads(line)
                    chunk = data.get("response", "")
                    full_response += chunk
                    token_count += 1
                    elapsed = time.time() - start
                    benchmark_state.update({
                        "tokens": token_count,
                        "tokens_per_sec": round(token_count / elapsed, 1) if elapsed > 0 else 0,
                        "elapsed": round(elapsed, 1),
                        "response": full_response,
                    })
                    if data.get("done"):
                        break

    elif backend == "mlx":
        url = f"{MLX_URL}/v1/chat/completions"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
            "max_tokens": 500,
        }
        with requests.post(url, json=payload, stream=True, timeout=120) as r:
            for line in r.iter_lines():
                if line and line.startswith(b"data: "):
                    raw = line[6:]
                    if raw == b"[DONE]":
                        break
                    data = json.loads(raw)
                    chunk = data["choices"][0].get("delta", {}).get("content", "")
                    full_response += chunk
                    token_count += 1
                    elapsed = time.time() - start
                    benchmark_state.update({
                        "tokens": token_count,
                        "tokens_per_sec": round(token_count / elapsed, 1) if elapsed > 0 else 0,
                        "elapsed": round(elapsed, 1),
                        "response": full_response,
                    })

except Exception as e:
    benchmark_state["error"] = str(e)
finally:
    benchmark_state["running"] = False
```

# ── HTTP Handler ──────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
def log_message(self, format, *args):
pass  # Suppress request logs

```
def send_json(self, data, status=200):
    body = json.dumps(data).encode()
    self.send_response(status)
    self.send_header("Content-Type", "application/json")
    self.send_header("Access-Control-Allow-Origin", "*")
    self.send_header("Content-Length", len(body))
    self.end_headers()
    self.wfile.write(body)

def do_OPTIONS(self):
    self.send_response(200)
    self.send_header("Access-Control-Allow-Origin", "*")
    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    self.send_header("Access-Control-Allow-Headers", "Content-Type")
    self.end_headers()

def do_GET(self):
    path = urlparse(self.path).path
    if path == "/stats":
        self.send_json(get_live_stats())
    elif path == "/info":
        self.send_json(get_system_info())
    elif path == "/models":
        self.send_json(get_available_models())
    elif path == "/health":
        self.send_json({"status": "ok"})
    else:
        self.send_json({"error": "not found"}, 404)

def do_POST(self):
    path = urlparse(self.path).path
    length = int(self.headers.get("Content-Length", 0))
    body = json.loads(self.rfile.read(length)) if length else {}

    if path == "/benchmark":
        if benchmark_state["running"]:
            self.send_json({"error": "Benchmark already running"}, 400)
            return
        model = body.get("model", "")
        backend = body.get("backend", "ollama")
        prompt = body.get("prompt", "Explain how a computer processor works in exactly 100 words.")
        t = threading.Thread(target=run_benchmark, args=(model, backend, prompt), daemon=True)
        t.start()
        self.send_json({"status": "started", "model": model, "backend": backend})
    else:
        self.send_json({"error": "not found"}, 404)
```

# ── Main ──────────────────────────────────────────────────────────────────────

if **name** == “**main**”:
print(f”🚀 LLM Benchmark Server running at http://localhost:{PORT}”)
print(f”📊 System stats: http://localhost:{PORT}/stats”)
print(f”🤖 Models: http://localhost:{PORT}/models”)
print(f”💡 Press Ctrl+C to stop\n”)
server = HTTPServer((“0.0.0.0”, PORT), Handler)
server.serve_forever()
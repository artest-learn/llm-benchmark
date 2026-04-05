# LLM Benchmark Dashboard

A real-time dashboard showing LLM performance alongside live system metrics.
Built for comparing local AI runtimes (Ollama, MLX) across Apple Silicon Macs.

## What it shows

- **CPU usage** — live percentage and frequency
- **RAM** — used vs available (critical for LLM performance)
- **Disk** — usage and read/write speed
- **Network** — sent/received KB/s
- **LLM Benchmark** — tokens generated, tokens/sec, elapsed time, live response streaming
- **System info** — chip name, OS, cores, architecture, local IP

## Setup

### 1. Install dependencies

```bash
pip3 install psutil requests
# or
uv pip install psutil requests
```

### 2. Make sure Ollama is running

```bash
ollama serve
```

### 3. Start the benchmark server

```bash
python3 server.py
```

### 4. Open the dashboard

Open `dashboard.html` in your browser — or access from another device on your network:

```
http://YOUR_MAC_IP:5555  # API
open dashboard.html      # Frontend
```

## Running with MLX

Start the MLX server instead of (or alongside) Ollama:

```bash
mlx_lm.server --model mlx-community/gemma-4-E2B-it-4bit --port 8080
```

The dashboard will automatically detect MLX models in the model dropdown.

## Comparing machines

1. Run `server.py` on each Mac
1. Open `dashboard.html` on each machine
1. Run the same prompt on each — compare tokens/sec side by side

## Video benchmark workflow

1. Start server on M2 and M4 Pro
1. Open dashboard on both — show side by side
1. Select same model on both
1. Hit RUN simultaneously
1. Watch tokens/sec race in real time
import os
import platform
import time
from datetime import datetime, timezone

import psutil
from flask import Flask, jsonify

app = Flask(__name__)
START_TIME = time.time()


def uptime_seconds() -> float:
    return round(time.time() - START_TIME, 2)


# ──────────────────────────────────────────────
# /health  — liveness check rapide
# ──────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({
        "status": "UP",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": uptime_seconds(),
        "host": platform.node(),
    }), 200


# ──────────────────────────────────────────────
# /metrics/cpu
# ──────────────────────────────────────────────
@app.route("/metrics/cpu")
def cpu_metrics():
    # interval=1 → bloquant 1 s pour une mesure précise
    usage_per_core = psutil.cpu_percent(interval=1, percpu=True)
    freq = psutil.cpu_freq()

    return jsonify({
        "cpu": {
            "logical_cores": psutil.cpu_count(logical=True),
            "physical_cores": psutil.cpu_count(logical=False),
            "usage_total_pct": round(sum(usage_per_core) / len(usage_per_core), 2),
            "usage_per_core_pct": usage_per_core,
            "frequency_mhz": {
                "current": round(freq.current, 1) if freq else None,
                "min": round(freq.min, 1) if freq else None,
                "max": round(freq.max, 1) if freq else None,
            },
            "load_avg_1_5_15": [round(x, 2) for x in psutil.getloadavg()],
        }
    }), 200


# ──────────────────────────────────────────────
# /metrics/memory
# ──────────────────────────────────────────────
@app.route("/metrics/memory")
def memory_metrics():
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()

    def to_mb(bytes_: int) -> float:
        return round(bytes_ / 1024 / 1024, 2)

    return jsonify({
        "ram": {
            "total_mb": to_mb(vm.total),
            "available_mb": to_mb(vm.available),
            "used_mb": to_mb(vm.used),
            "free_mb": to_mb(vm.free),
            "usage_pct": vm.percent,
        },
        "swap": {
            "total_mb": to_mb(sw.total),
            "used_mb": to_mb(sw.used),
            "free_mb": to_mb(sw.free),
            "usage_pct": sw.percent,
        },
    }), 200


# ──────────────────────────────────────────────
# /metrics/disk
# ──────────────────────────────────────────────
@app.route("/metrics/disk")
def disk_metrics():
    partitions = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            partitions.append({
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": round(usage.total / 1024 ** 3, 2),
                "used_gb": round(usage.used / 1024 ** 3, 2),
                "free_gb": round(usage.free / 1024 ** 3, 2),
                "usage_pct": usage.percent,
            })
        except PermissionError:
            # Certains mountpoints sont inaccessibles dans un conteneur
            continue

    io = psutil.disk_io_counters()
    return jsonify({
        "partitions": partitions,
        "io_counters": {
            "read_count": io.read_count if io else None,
            "write_count": io.write_count if io else None,
            "read_mb": round(io.read_bytes / 1024 ** 2, 2) if io else None,
            "write_mb": round(io.write_bytes / 1024 ** 2, 2) if io else None,
        },
    }), 200


# ──────────────────────────────────────────────
# /metrics  — snapshot complet (tous les indicateurs)
# ──────────────────────────────────────────────
@app.route("/metrics")
def all_metrics():
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    cpu_pct = psutil.cpu_percent(interval=1)

    return jsonify({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": uptime_seconds(),
        "cpu_usage_pct": cpu_pct,
        "ram_usage_pct": vm.percent,
        "ram_available_mb": round(vm.available / 1024 ** 2, 2),
        "swap_usage_pct": sw.percent,
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
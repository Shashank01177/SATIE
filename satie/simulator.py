import numpy as np
import pandas as pd

def simulate_network(n_devices=20, duration_s=600, seed=42):
    """Create 1-second lightweight health signals for virtual network devices."""
    rng = np.random.default_rng(seed)
    rows = []
    events = []
    for d in range(n_devices):
        device = f"NODE-{d+1:03d}"
        base_cpu = rng.uniform(15, 45)
        base_latency = rng.uniform(8, 35)
        base_traffic = rng.uniform(100, 700)
        # Each device gets one or two simulated stress windows.
        starts = []
        if duration_s >= 180:
            start = int(rng.integers(60, max(61, duration_s - 60)))
            length = int(rng.integers(35, min(100, duration_s - start) + 1))
            starts.append((start, min(duration_s - 1, start + length)))
        if duration_s >= 500 and rng.random() < 0.35:
            start2 = int(rng.integers(200, duration_s - 30))
            starts.append((start2, min(duration_s - 1, start2 + int(rng.integers(20, 60)))))
        for a, b in starts:
            events.append({"device_id": device, "start_s": a, "end_s": b, "event": "simulated congestion"})
        for t in range(duration_s):
            stressed = any(a <= t <= b for a, b in starts)
            ramp = 0.0
            if stressed:
                # Add a gradual rise, a noisy plateau, then a gradual recovery.
                active = next(( (a,b) for a,b in starts if a <= t <= b), None)
                a,b = active
                phase = (t-a)/max(1, b-a)
                ramp = 0.5 + 0.5*np.sin(np.pi*phase)
            cpu = np.clip(base_cpu + rng.normal(0, 3) + 48*ramp, 1, 99)
            latency = np.clip(base_latency + rng.normal(0, 2) + 170*ramp, 1, 500)
            loss = np.clip(rng.normal(0.08, 0.04) + 9*ramp, 0, 30)
            traffic = np.clip(base_traffic + rng.normal(0, 25) + 250*ramp, 1, 2000)
            # Lightweight signals are available each second; expensive detailed telemetry is sampled adaptively.
            rows.append({
                "time_s": t, "device_id": device,
                "cpu_pct": round(float(cpu), 2),
                "latency_ms": round(float(latency), 2),
                "packet_loss_pct": round(float(loss), 3),
                "traffic_mbps": round(float(traffic), 2),
                "event_active": int(stressed)
            })
    return pd.DataFrame(rows), pd.DataFrame(events)


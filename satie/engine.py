import pandas as pd
from .policy import AdaptivePolicy

def _event_windows(raw):
    windows = []
    for device_id, group in raw.sort_values("time_s").groupby("device_id"):
        active_times = group.loc[group.event_active == 1, "time_s"].astype(int).tolist()
        if not active_times:
            continue
        start = previous = active_times[0]
        for t in active_times[1:]:
            if t > previous + 1:
                windows.append((device_id, start, previous))
                start = t
            previous = t
        windows.append((device_id, start, previous))
    return windows

def run_experiment(raw_data, intervals=None):
    policy = AdaptivePolicy(intervals)
    raw = raw_data.sort_values(["device_id", "time_s"])
    samples = []
    for device_id, group in raw.groupby("device_id", sort=True):
        next_due = 0
        for row in group.itertuples(index=False):
            decision = policy.decide(device_id, row)
            if row.time_s >= next_due:
                samples.append({
                    "time_s": row.time_s, "device_id": device_id,
                    "cpu_pct": row.cpu_pct, "latency_ms": row.latency_ms,
                    "packet_loss_pct": row.packet_loss_pct,
                    "traffic_mbps": row.traffic_mbps,
                    **decision, "event_active": row.event_active
                })
                next_due = row.time_s + decision["sampling_interval_s"]

    sample_df = pd.DataFrame(samples)
    fixed_count, adaptive_count = len(raw), len(sample_df)
    windows = _event_windows(raw)
    event_rows, delays, captured_windows = [], [], 0
    for device_id, start, end in windows:
        times = sample_df.loc[
            (sample_df.device_id == device_id) &
            (sample_df.time_s >= start) &
            (sample_df.time_s <= end), "time_s"
        ].tolist()
        captured = bool(times)
        if captured:
            captured_windows += 1
            delays.append(min(times) - start)
        event_rows.append({
            "device_id": device_id, "event_start_s": start, "event_end_s": end,
            "event_duration_s": end-start+1, "captured": captured,
            "first_sample_delay_s": min(times)-start if captured else None
        })

    capture_pct = 100*captured_windows/len(windows) if windows else 100.0
    summary = {
        "devices": raw.device_id.nunique(),
        "fixed_samples": fixed_count,
        "adaptive_samples": adaptive_count,
        "sample_reduction_pct": 100*(1-adaptive_count/fixed_count) if fixed_count else 0,
        "anomaly_capture_pct": capture_pct,
        "event_windows": len(windows),
        "mean_event_sample_delay_s": sum(delays)/len(delays) if delays else None
    }
    return {"detail": raw, "samples": sample_df, "summary": summary,
            "events": pd.DataFrame(event_rows)}

def summarize(result):
    return result["summary"]

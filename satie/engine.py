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


def _build_record(device_id, row, decision, retention_reason, tx_interval_s):
    return {
        "time_s": row.time_s,
        "device_id": device_id,
        "cpu_pct": row.cpu_pct,
        "latency_ms": row.latency_ms,
        "packet_loss_pct": row.packet_loss_pct,
        "traffic_mbps": row.traffic_mbps,
        **decision,
        "effective_tx_interval_s": int(tx_interval_s),
        "event_active": row.event_active,
        "retention_reason": retention_reason,
    }


def run_experiment(raw_data, buffer_window_s=5, healthy_windows_per_tx=3):
    """
    Continuously buffer 1-second telemetry locally per device.
    - Each `buffer_window_s` (e.g. 5s) window is checked locally.
    - If healthy (`normal`), redundant ticks are purged; 1 summary sample (the last
      tick of the window) is transmitted every `healthy_windows_per_tx` healthy windows.
    - If any risk (`watch`, `alert`, `critical`) occurs mid-window, the entire
      current local buffer is flushed immediately (`buffer_flush_on_risk`) and live
      1s telemetry streams (`risk_stream`) until the device returns to normal.
    """
    policy = AdaptivePolicy()
    buffer_window_s = max(1, int(buffer_window_s))
    healthy_windows_per_tx = max(1, int(healthy_windows_per_tx))
    normal_tx_s = buffer_window_s * healthy_windows_per_tx
    raw = raw_data.sort_values(["device_id", "time_s"])

    samples = []
    discarded_normal = 0
    flushed_pre_anomaly = 0

    for device_id, group in raw.groupby("device_id", sort=True):
        buffer = []
        healthy_streak = 0

        for row in group.itertuples(index=False):
            decision = policy.decide(device_id, row)
            is_elevated = decision["risk_level"] != "normal"

            if is_elevated:
                healthy_streak = 0
                for buffered_rec in buffer:
                    buffered_rec["retention_reason"] = "buffer_flush_on_risk"
                    buffered_rec["effective_tx_interval_s"] = 1
                    samples.append(buffered_rec)
                    flushed_pre_anomaly += 1
                buffer.clear()

                samples.append(_build_record(device_id, row, decision, "risk_stream", 1))
            else:
                buffer.append(_build_record(device_id, row, decision, "buffered", normal_tx_s))
                if len(buffer) >= buffer_window_s:
                    healthy_streak += 1
                    if healthy_streak >= healthy_windows_per_tx:
                        summary_rec = buffer[-1]
                        summary_rec["retention_reason"] = "normal_summary"
                        samples.append(summary_rec)
                        discarded_normal += len(buffer) - 1
                        healthy_streak = 0
                    else:
                        discarded_normal += len(buffer)
                    buffer.clear()

        if buffer:
            summary_rec = buffer[-1]
            summary_rec["retention_reason"] = "normal_summary"
            samples.append(summary_rec)
            discarded_normal += len(buffer) - 1
            buffer.clear()

    sample_df = pd.DataFrame(samples)
    fixed_count, adaptive_count = len(raw), len(sample_df)
    windows = _event_windows(raw)
    event_rows, delays, captured_windows = [], [], 0
    for device_id, start, end in windows:
        times = sample_df.loc[
            (sample_df.device_id == device_id)
            & (sample_df.time_s >= start)
            & (sample_df.time_s <= end),
            "time_s",
        ].tolist()
        captured = bool(times)
        if captured:
            captured_windows += 1
            delays.append(min(times) - start)
        event_rows.append({
            "device_id": device_id,
            "event_start_s": start,
            "event_end_s": end,
            "event_duration_s": end - start + 1,
            "captured": captured,
            "first_sample_delay_s": min(times) - start if captured else None,
        })

    capture_pct = 100 * captured_windows / len(windows) if windows else 100.0
    summary = {
        "devices": raw.device_id.nunique(),
        "buffer_window_s": buffer_window_s,
        "healthy_windows_per_tx": healthy_windows_per_tx,
        "effective_normal_tx_s": normal_tx_s,
        "fixed_samples": fixed_count,
        "buffered_total_samples": fixed_count,
        "adaptive_samples": adaptive_count,
        "discarded_normal_samples": discarded_normal,
        "flushed_pre_anomaly_samples": flushed_pre_anomaly,
        "sample_reduction_pct": 100 * (1 - adaptive_count / fixed_count) if fixed_count else 0,
        "anomaly_capture_pct": capture_pct,
        "event_windows": len(windows),
        "mean_event_sample_delay_s": sum(delays) / len(delays) if delays else None,
    }
    return {
        "detail": raw,
        "samples": sample_df,
        "summary": summary,
        "events": pd.DataFrame(event_rows),
    }


def summarize(result):
    return result["summary"]

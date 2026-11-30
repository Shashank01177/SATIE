from collections import deque
import numpy as np


class AdaptivePolicy:
    """
    Lightweight risk-scoring policy for continuous 1s telemetry buffering.
    Evaluates normalized CPU, latency, packet loss, and short-term positive trends.
    """

    def __init__(self):
        self.history = {}

    def decide(self, device_id, row):
        hist = self.history.setdefault(device_id, deque(maxlen=8))
        current = np.array([row.cpu_pct, row.latency_ms, row.packet_loss_pct], dtype=float)
        if hist:
            previous = hist[-1]
            # Positive change is normalised to avoid mixing units.
            cpu_rise = max(0, current[0] - previous[0]) / 20.0
            latency_rise = max(0, current[1] - previous[1]) / 80.0
            loss_rise = max(0, current[2] - previous[2]) / 5.0
        else:
            cpu_rise = latency_rise = loss_rise = 0.0

        # Normalised current-state indicators.
        cpu_score = np.clip(current[0] / 100.0, 0, 1)
        latency_score = np.clip(current[1] / 300.0, 0, 1)
        loss_score = np.clip(current[2] / 15.0, 0, 1)
        trend_score = np.clip((cpu_rise + latency_rise + loss_rise) / 3.0, 0, 1)

        risk = float(np.clip(
            0.25 * cpu_score + 0.30 * latency_score + 0.25 * loss_score + 0.20 * trend_score,
            0, 1,
        ))
        hist.append(current)

        if risk >= 0.75:
            level = "critical"
        elif risk >= 0.50:
            level = "alert"
        elif risk >= 0.25:
            level = "watch"
        else:
            level = "normal"

        return {"risk_score": round(risk, 4), "risk_level": level}

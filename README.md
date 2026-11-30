# SATIE — Self-Adaptive Telemetry Intelligence Engine

A software-only educational prototype that simulates telecom network devices and dynamically changes the sampling interval for detailed telemetry.

## Important design distinction

The prototype assumes lightweight health signals (CPU, latency, packet loss) are available every second. SATIE uses these low-cost signals to decide when to collect a more detailed telemetry record. This avoids the circular assumption that a collector can decide using detailed data it has not yet collected.

## Run locally

Requires Python 3.10 or newer.

```bash
# 1. Create and activate a virtual environment (recommended)
python -m venv .venv

# Windows:
.venv\\Scripts\\activate

# macOS/Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the dashboard
streamlit run app.py
```

Streamlit will print a local URL, usually http://localhost:8501.

## What is included

- `app.py`: interactive dashboard
- `satie/simulator.py`: generates virtual device telemetry and congestion windows
- `satie/policy.py`: transparent risk-aware sampling policy
- `satie/engine.py`: adaptive collection and fixed-baseline comparison

## Current prototype behaviour

- Generates one-second lightweight signals for each simulated device.
- Calculates a risk score using current CPU, latency, packet loss and short-term positive trends.
- Chooses a detailed telemetry collection interval from four configurable levels.
- Compares adaptive sample count with a fixed one-second baseline.
- Reports event-window sample coverage.

## Research limitations — read before making claims

This is a first working prototype, not a validated production telecom system or a novel research result.

1. The current policy is a heuristic, not a trained machine-learning model.
2. The simulated lightweight signals are assumed available each second.
3. Event-window capture measures whether at least one detailed sample lands inside each simulated event window; it is not the same as anomaly-detection recall.
4. The simulator's event labels are synthetic and are used only for evaluation.
5. Real network integration, security, multi-vendor data models and production scalability are not implemented.

## Suggested next research steps

1. Compare fixed, threshold-based and SATIE adaptive sampling on identical scenarios.
2. Add event-triggered sampling and hysteresis to avoid rapid switching.
3. Add a hard bandwidth/storage budget and formulate sampling as a constrained optimisation problem.
4. Evaluate event detection recall, detection delay, data volume and CPU overhead over multiple random seeds.
5. Test against public network telemetry datasets or a reproducible network emulator before making research claims.

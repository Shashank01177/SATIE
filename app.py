import streamlit as st
import pandas as pd
import plotly.express as px
from satie.simulator import simulate_network
from satie.engine import run_experiment

st.set_page_config(page_title="SATIE | Adaptive Telemetry", page_icon="📡", layout="wide")
st.title("📡 SATIE — Self-Adaptive Telemetry Intelligence Engine")
st.caption("Software-only prototype | Telecom & telematics continuous 1s buffer with conditional purge & anomaly flush")

with st.sidebar:
    st.header("Simulation settings")
    devices = st.slider("Virtual network devices", 5, 100, 20, 5)
    duration = st.slider("Simulation duration (seconds)", 120, 1800, 600, 60)
    seed = st.number_input("Random seed", min_value=1, max_value=99999, value=42)
    st.markdown("---")
    st.markdown("**Edge buffer & transmission policy**")
    buffer_window = st.slider("Local buffer window (seconds)", 2, 30, 5, 1)
    healthy_windows = st.slider("Transmit every N healthy windows", 1, 10, 3, 1)
    st.caption(
        f"Healthy state: buffers every 1s, purges redundant ticks every {buffer_window}s, and transmits 1 summary every {buffer_window * healthy_windows}s. Any risk flushes the full buffer at 1s."
    )
    run = st.button("▶ Run simulation", type="primary", use_container_width=True)

if "results" not in st.session_state:
    st.session_state.results = None

if run:
    with st.spinner("Buffering 1s telemetry and running conditional purge/flush..."):
        raw, _ = simulate_network(devices, duration, int(seed))
        st.session_state.results = run_experiment(
            raw,
            buffer_window_s=buffer_window,
            healthy_windows_per_tx=healthy_windows,
        )

result = st.session_state.results
if result is None:
    st.info("Choose your simulation settings and click **Run simulation** to generate a network.")
    st.markdown("""
    ### What this prototype demonstrates
    - **Continuous 1-second local buffering**: Every device's telemetry is captured continuously at the edge so mid-window problems are never missed.
    - **Windowed purge & frequency-controlled transmission**: Healthy windows are purged locally and only 1 summary sample is transmitted after every N healthy windows (e.g., every 3 × 5s = 15s).
    - **Pre-problem buffer flush**: When an anomaly/risk (`watch`, `alert`, `critical`) appears mid-window, the entire local buffer is flushed to the main model so full pre-problem context is preserved.
    """)
    st.stop()

detail = result["detail"]
summary = result["summary"]
events = result["events"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Devices simulated", f"{summary['devices']}")
c2.metric("Sent to main model", f"{summary['adaptive_samples']:,}")
c3.metric("Model load reduction", f"{summary['sample_reduction_pct']:.1f}%")
c4.metric("Event-window capture", f"{summary['anomaly_capture_pct']:.1f}%")

b1, b2, b3, b4 = st.columns(4)
b1.metric("Locally buffered (1s)", f"{summary['buffered_total_samples']:,}")
b2.metric("Normal samples purged", f"{summary['discarded_normal_samples']:,}")
b3.metric("Pre-problem samples rescued", f"{summary['flushed_pre_anomaly_samples']:,}")
b4.metric("Healthy tx cadence", f"1 / {summary['effective_normal_tx_s']}s")

st.subheader("1. Network health over time (1s continuous local buffer)")
device_options = sorted(detail["device_id"].unique().tolist())
selected = st.selectbox("Choose a device", device_options)
one = detail[detail.device_id == selected]
fig = px.line(
    one,
    x="time_s",
    y=["cpu_pct", "latency_ms", "packet_loss_pct"],
    title=f"Continuous 1s health signals — {selected}",
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("2. Telemetry forwarded to main model (summary vs flushed)")
samples = result["samples"]
s_one = samples[samples.device_id == selected]
if not s_one.empty:
    fig2 = px.scatter(
        s_one,
        x="time_s",
        y="risk_score",
        color="retention_reason",
        symbol="risk_level",
        title=(
            f"Forwarded telemetry — {selected} "
            f"(window={summary['buffer_window_s']}s, every {summary['healthy_windows_per_tx']} healthy windows)"
        ),
        labels={"risk_score": "Risk score", "retention_reason": "Retention reason"},
    )
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.warning("No forwarded samples were recorded for this device.")

st.subheader("3. Main model load: fixed 1s forwarding vs SATIE buffer & purge")
comparison = pd.DataFrame({
    "Category": [
        "Fixed 1s forwarding (no purge)",
        "Sent to main model (SATIE)",
        "Purged healthy buffer ticks",
    ],
    "Samples": [
        summary["fixed_samples"],
        summary["adaptive_samples"],
        summary["discarded_normal_samples"],
    ],
})
fig3 = px.bar(
    comparison,
    x="Category",
    y="Samples",
    text="Samples",
    title="Telemetry volume comparison",
)
st.plotly_chart(fig3, use_container_width=True)

st.subheader("4. Forwarded sample records")
st.dataframe(samples.head(30), use_container_width=True)
st.subheader("5. Simulated anomaly windows")
st.dataframe(events, use_container_width=True)

csv = samples.to_csv(index=False).encode("utf-8")
st.download_button("⬇ Download forwarded telemetry CSV", csv, "satie_samples.csv", "text/csv")
st.caption("Research note: this is a prototype using simulated data and a continuous-buffer + conditional-purge policy, not a validated production telecom system.")

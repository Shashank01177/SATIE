import streamlit as st
import pandas as pd
import plotly.express as px
from satie.simulator import simulate_network
from satie.engine import run_experiment, summarize

st.set_page_config(page_title="SATIE | Adaptive Telemetry", page_icon="📡", layout="wide")
st.title("📡 SATIE — Self-Adaptive Telemetry Intelligence Engine")
st.caption("Software-only prototype | Simulated telecom network telemetry")

with st.sidebar:
    st.header("Simulation settings")
    devices = st.slider("Virtual network devices", 5, 100, 20, 5)
    duration = st.slider("Simulation duration (seconds)", 120, 1800, 600, 60)
    seed = st.number_input("Random seed", min_value=1, max_value=99999, value=42)
    st.markdown("---")
    st.markdown("**Adaptive sampling intervals**")
    normal = st.number_input("Normal (seconds)", 5, 120, 30)
    watch = st.number_input("Watch (seconds)", 2, 60, 10)
    alert = st.number_input("Alert (seconds)", 1, 30, 3)
    critical = st.number_input("Critical (seconds)", 1, 10, 1)
    run = st.button("▶ Run simulation", type="primary", use_container_width=True)

if "results" not in st.session_state:
    st.session_state.results = None

if run:
    if not (normal >= watch >= alert >= critical):
        st.error("Intervals must descend: Normal ≥ Watch ≥ Alert ≥ Critical.")
    else:
        with st.spinner("Simulating network and running adaptive collection..."):
            raw, _ = simulate_network(devices, duration, int(seed))
            st.session_state.results = run_experiment(
                raw, {"normal": normal, "watch": watch, "alert": alert, "critical": critical}
            )

result = st.session_state.results
if result is None:
    st.info("Choose your simulation settings and click **Run simulation** to generate a network.")
    st.markdown("""
    ### What this prototype demonstrates
    - Generates virtual devices with changing CPU, latency, packet loss and traffic.
    - Uses lightweight health signals to decide when detailed telemetry should be sampled.
    - Compares adaptive collection against a fixed 1-second baseline.
    - Reports data reduction and anomaly-capture performance.
    """)
    st.stop()

detail = result["detail"]
summary = result["summary"]
events = result["events"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Devices simulated", f"{summary['devices']}")
c2.metric("Detailed samples saved", f"{summary['adaptive_samples']:,}")
c3.metric("Sample reduction", f"{summary['sample_reduction_pct']:.1f}%")
c4.metric("Event-window capture", f"{summary['anomaly_capture_pct']:.1f}%")

st.subheader("1. Network health over time")
device_options = sorted(detail["device_id"].unique().tolist())
selected = st.selectbox("Choose a device", device_options)
one = detail[detail.device_id == selected]
fig = px.line(one, x="time_s", y=["cpu_pct", "latency_ms", "packet_loss_pct"],
              title=f"Lightweight health signals — {selected}")
st.plotly_chart(fig, use_container_width=True)

st.subheader("2. Adaptive collection decisions")
samples = result["samples"]
s_one = samples[samples.device_id == selected]
if not s_one.empty:
    fig2 = px.scatter(s_one, x="time_s", y="sampling_interval_s", color="risk_level",
                      title=f"Detailed telemetry sampling interval — {selected}",
                      labels={"sampling_interval_s": "Next collection interval (seconds)"})
    fig2.update_yaxes(autorange="reversed")
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.warning("No detailed samples were recorded for this device.")

st.subheader("3. Fixed sampling vs adaptive sampling")
comparison = pd.DataFrame({
    "Strategy": ["Fixed 1-second sampling", "SATIE adaptive sampling"],
    "Samples": [summary["fixed_samples"], summary["adaptive_samples"]]
})
fig3 = px.bar(comparison, x="Strategy", y="Samples", text="Samples",
              title="Number of detailed telemetry samples")
st.plotly_chart(fig3, use_container_width=True)

m1, m2, m3 = st.columns(3)
m1.metric("Fixed baseline samples", f"{summary['fixed_samples']:,}")
m2.metric("Adaptive samples", f"{summary['adaptive_samples']:,}")
m3.metric("Event-window capture", f"{summary['anomaly_capture_pct']:.1f}%")

st.subheader("4. Sample records")
st.dataframe(samples.head(30), use_container_width=True)
st.subheader("5. Simulated anomaly windows")
st.dataframe(events, use_container_width=True)

csv = samples.to_csv(index=False).encode("utf-8")
st.download_button("⬇ Download adaptive telemetry CSV", csv, "satie_samples.csv", "text/csv")
st.caption("Research note: this is a prototype using simulated data and an initial heuristic policy, not a validated production telecom system.")

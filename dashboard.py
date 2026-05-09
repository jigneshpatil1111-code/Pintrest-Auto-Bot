"""
dashboard.py — Module 5: The Live Command Center
A premium Streamlit dashboard with real-time analytics.
Usage: streamlit run dashboard.py
"""

import os
import sys
import time
from datetime import datetime, date
from pathlib import Path

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import ASSETS_DIR, SCHEDULE_HOUR, SCHEDULE_MINUTE, TIMEZONE
from database import (
    init_db, get_recent_products, get_todays_logs, get_recent_logs,
    get_daily_costs, get_monthly_costs, get_cost_breakdown,
    get_top_pins, get_total_analytics,
)

# ── Page Config ──────────────────────────────────────────────
st.set_page_config(
    page_title="Affiliate Marketing Command Center",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    /* Global styles */
    .stApp {
        font-family: 'Inter', sans-serif;
    }

    /* Main header */
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem 2.5rem;
        border-radius: 16px;
        margin-bottom: 2rem;
        color: white;
        box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);
    }
    .main-header h1 {
        font-size: 2rem;
        font-weight: 800;
        margin: 0 0 0.3rem 0;
        letter-spacing: -0.5px;
    }
    .main-header p {
        font-size: 1rem;
        opacity: 0.85;
        margin: 0;
        font-weight: 300;
    }

    /* Metric cards */
    .metric-card {
        background: linear-gradient(145deg, #1e1e2e, #2a2a3e);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 16px;
        padding: 1.5rem;
        text-align: center;
        box-shadow: 0 4px 20px rgba(0,0,0,0.2);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .metric-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 8px 30px rgba(0,0,0,0.3);
    }
    .metric-card .icon {
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
    }
    .metric-card .value {
        font-size: 2rem;
        font-weight: 700;
        color: #ffffff;
        margin: 0.3rem 0;
    }
    .metric-card .label {
        font-size: 0.85rem;
        color: #a0a0b0;
        font-weight: 400;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    /* Status badge */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 8px 18px;
        border-radius: 50px;
        font-weight: 600;
        font-size: 0.9rem;
    }
    .status-success {
        background: rgba(34, 197, 94, 0.15);
        color: #22c55e;
        border: 1px solid rgba(34, 197, 94, 0.3);
    }
    .status-failed {
        background: rgba(239, 68, 68, 0.15);
        color: #ef4444;
        border: 1px solid rgba(239, 68, 68, 0.3);
    }
    .status-pending {
        background: rgba(234, 179, 8, 0.15);
        color: #eab308;
        border: 1px solid rgba(234, 179, 8, 0.3);
    }
    .status-idle {
        background: rgba(148, 163, 184, 0.15);
        color: #94a3b8;
        border: 1px solid rgba(148, 163, 184, 0.3);
    }

    /* Section headers */
    .section-header {
        font-size: 1.3rem;
        font-weight: 700;
        color: #e2e8f0;
        margin: 1.5rem 0 1rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 2px solid rgba(102, 126, 234, 0.3);
        display: flex;
        align-items: center;
        gap: 10px;
    }

    /* Leaderboard */
    .leaderboard-item {
        background: linear-gradient(145deg, #1a1a2e, #252540);
        border: 1px solid rgba(255,255,255,0.05);
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.6rem;
        display: flex;
        align-items: center;
        gap: 1rem;
        transition: all 0.2s ease;
    }
    .leaderboard-item:hover {
        border-color: rgba(102, 126, 234, 0.4);
        background: linear-gradient(145deg, #1e1e35, #2a2a4a);
    }
    .rank {
        font-size: 1.5rem;
        font-weight: 800;
        min-width: 40px;
    }
    .rank-1 { color: #ffd700; }
    .rank-2 { color: #c0c0c0; }
    .rank-3 { color: #cd7f32; }
    .rank-other { color: #64748b; }

    /* Activity feed */
    .activity-row {
        background: rgba(30, 30, 46, 0.6);
        border-radius: 10px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.4rem;
        border-left: 3px solid #667eea;
    }

    /* Sidebar */
    .sidebar-info {
        background: rgba(102, 126, 234, 0.1);
        border: 1px solid rgba(102, 126, 234, 0.2);
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
    }

    /* Hide streamlit defaults */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display: none;}

    /* Tables */
    .stDataFrame {
        border-radius: 12px;
        overflow: hidden;
    }
</style>
""", unsafe_allow_html=True)

# ── Initialise DB ────────────────────────────────────────────
init_db()


# ═══════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("### ⚙️ Control Panel")
    st.markdown("---")

    st.markdown(f"""
    <div class="sidebar-info">
        <strong>📅 Schedule</strong><br>
        Daily at {SCHEDULE_HOUR:02d}:{SCHEDULE_MINUTE:02d} ({TIMEZONE})<br><br>
        <strong>🕐 Current Time</strong><br>
        {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    </div>
    """, unsafe_allow_html=True)

    if st.button("🔄 Refresh Dashboard", use_container_width=True):
        st.rerun()

    if st.button("▶️ Run Pipeline Now", use_container_width=True, type="primary"):
        with st.spinner("Running pipeline..."):
            try:
                from main import run_pipeline
                success = run_pipeline()
                if success:
                    st.success("Pipeline completed successfully!")
                else:
                    st.error("Pipeline completed with errors.")
            except Exception as e:
                st.error(f"Pipeline failed: {e}")
        st.rerun()

    st.markdown("---")
    st.markdown("### 📊 Quick Stats")
    products = get_recent_products(limit=100)
    logs = get_recent_logs(limit=100)
    st.metric("Total Products Posted", len(products))
    success_count = sum(1 for l in logs if l["status"] == "success")
    st.metric("Successful Posts", success_count)

    # Auto-refresh toggle
    st.markdown("---")
    auto_refresh = st.checkbox("🔁 Auto-refresh (30s)", value=False)
    if auto_refresh:
        time.sleep(30)
        st.rerun()


# ═══════════════════════════════════════════════════════════════
# MAIN HEADER
# ═══════════════════════════════════════════════════════════════
st.markdown("""
<div class="main-header">
    <h1>🚀 Affiliate Marketing Command Center</h1>
    <p>Autonomous trend discovery • AI content generation • Multi-platform syndication</p>
</div>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
# ROW 1: SYSTEM HEALTH + API COSTS
# ═══════════════════════════════════════════════════════════════
col1, col2 = st.columns([1, 1])

# ── System Health ────────────────────────────────────────────
with col1:
    st.markdown('<div class="section-header">🟢 System Health</div>', unsafe_allow_html=True)

    todays_logs = get_todays_logs()

    if not todays_logs:
        status_class = "status-idle"
        status_text = "⏸️ No activity today"
        status_detail = "Pipeline has not run today yet."
    else:
        successes = sum(1 for l in todays_logs if l["status"] == "success")
        failures = sum(1 for l in todays_logs if l["status"] == "failed")
        skipped = sum(1 for l in todays_logs if l["status"] == "skipped")

        if failures == 0 and successes > 0:
            status_class = "status-success"
            status_text = f"✅ All Systems Operational — {successes} posts successful"
            status_detail = "Today's pipeline ran without errors."
        elif failures > 0 and successes > 0:
            status_class = "status-pending"
            status_text = f"⚠️ Partial Success — {successes} ok, {failures} failed"
            status_detail = "Some posts encountered errors."
        elif failures > 0:
            status_class = "status-failed"
            status_text = f"❌ Pipeline Failed — {failures} errors"
            status_detail = "All posting attempts failed today."
        else:
            status_class = "status-pending"
            status_text = f"○ {skipped} posts skipped (no API keys)"
            status_detail = "Configure API keys to enable posting."

    st.markdown(f'<span class="status-badge {status_class}">{status_text}</span>', unsafe_allow_html=True)
    st.caption(status_detail)

    # Platform breakdown
    if todays_logs:
        platform_stats = {}
        for log in todays_logs:
            p = log["platform"]
            if p not in platform_stats:
                platform_stats[p] = {"success": 0, "failed": 0, "skipped": 0}
            platform_stats[p][log["status"]] = platform_stats[p].get(log["status"], 0) + 1

        pcols = st.columns(len(platform_stats))
        icons = {"pinterest": "📌", "instagram": "📸", "twitter": "🐦"}
        for i, (platform, stats) in enumerate(platform_stats.items()):
            with pcols[i]:
                total = stats["success"] + stats["failed"]
                icon = icons.get(platform, "📱")
                st.metric(
                    f"{icon} {platform.title()}",
                    f"{stats['success']}/{total}",
                    delta="OK" if stats["failed"] == 0 else f"{stats['failed']} failed",
                    delta_color="normal" if stats["failed"] == 0 else "inverse",
                )

# ── API Cost Tracker ─────────────────────────────────────────
with col2:
    st.markdown('<div class="section-header">💰 API Cost Tracker</div>', unsafe_allow_html=True)

    daily_cost = get_daily_costs()
    monthly_cost = get_monthly_costs()

    cost_cols = st.columns(2)
    with cost_cols[0]:
        st.markdown(f"""
        <div class="metric-card">
            <div class="icon">📅</div>
            <div class="value">${daily_cost:.4f}</div>
            <div class="label">Today's Cost</div>
        </div>
        """, unsafe_allow_html=True)

    with cost_cols[1]:
        st.markdown(f"""
        <div class="metric-card">
            <div class="icon">📆</div>
            <div class="value">${monthly_cost:.2f}</div>
            <div class="label">This Month</div>
        </div>
        """, unsafe_allow_html=True)

    # Cost breakdown chart
    breakdown = get_cost_breakdown()
    if breakdown:
        df_costs = pd.DataFrame(breakdown)
        fig = px.bar(
            df_costs, x="day", y="total", color="provider",
            title="Daily API Costs",
            color_discrete_map={
                "openai": "#10b981",
                "gemini": "#3b82f6",
                "dalle": "#f59e0b",
            },
        )
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#e2e8f0",
            showlegend=True,
            height=250,
            margin=dict(l=20, r=20, t=40, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No API cost data yet. Run the pipeline to start tracking.")


# ═══════════════════════════════════════════════════════════════
# ROW 2: LIVE METRICS + TOP LEADERBOARD
# ═══════════════════════════════════════════════════════════════
st.markdown("---")
col3, col4 = st.columns([1, 1])

# ── Live Metrics ─────────────────────────────────────────────
with col3:
    st.markdown('<div class="section-header">📊 Live Metrics</div>', unsafe_allow_html=True)

    analytics = get_total_analytics()

    metric_cols = st.columns(3)
    metrics_data = [
        ("👁️", f"{analytics['total_impressions']:,}", "Impressions"),
        ("💾", f"{analytics['total_saves']:,}", "Saves"),
        ("🔗", f"{analytics['total_clicks']:,}", "Outbound Clicks"),
    ]

    for i, (icon, value, label) in enumerate(metrics_data):
        with metric_cols[i]:
            st.markdown(f"""
            <div class="metric-card">
                <div class="icon">{icon}</div>
                <div class="value">{value}</div>
                <div class="label">{label}</div>
            </div>
            """, unsafe_allow_html=True)

    # Engagement funnel
    imp = max(analytics["total_impressions"], 1)
    saves = analytics["total_saves"]
    clicks = analytics["total_clicks"]

    fig_funnel = go.Figure(go.Funnel(
        y=["Impressions", "Saves", "Outbound Clicks"],
        x=[imp, saves, clicks],
        textinfo="value+percent initial",
        marker=dict(color=["#667eea", "#764ba2", "#f59e0b"]),
    ))
    fig_funnel.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#e2e8f0",
        height=250,
        margin=dict(l=20, r=20, t=20, b=20),
        showlegend=False,
    )
    st.plotly_chart(fig_funnel, use_container_width=True)

# ── Top Leaderboard ──────────────────────────────────────────
with col4:
    st.markdown('<div class="section-header">🏆 Top Performing Pins</div>', unsafe_allow_html=True)

    top_pins = get_top_pins(limit=5)

    if top_pins:
        for i, pin in enumerate(top_pins, 1):
            rank_class = f"rank-{i}" if i <= 3 else "rank-other"
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            medal = medals.get(i, f"#{i}")

            st.markdown(f"""
            <div class="leaderboard-item">
                <span class="rank {rank_class}">{medal}</span>
                <div style="flex: 1;">
                    <div style="font-weight: 600; color: #e2e8f0; font-size: 0.95rem;">
                        {pin['product_name'][:50]}
                    </div>
                    <div style="color: #94a3b8; font-size: 0.8rem; margin-top: 2px;">
                        👁️ {pin.get('impressions', 0):,} impressions •
                        💾 {pin.get('saves', 0):,} saves •
                        🔗 {pin.get('outbound_clicks', 0):,} clicks
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No analytics data yet. Data will appear after Pinterest syncs.")

        # Show placeholder leaderboard
        placeholder_data = [
            {"name": "Waiting for first pin...", "clicks": 0, "saves": 0},
        ]
        for item in placeholder_data:
            st.markdown(f"""
            <div class="leaderboard-item" style="opacity: 0.5;">
                <span class="rank rank-other">—</span>
                <div style="flex: 1;">
                    <div style="font-weight: 500; color: #64748b;">{item['name']}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
# ROW 3: RECENT ACTIVITY
# ═══════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown('<div class="section-header">📋 Recent Activity — Last 10 Products</div>', unsafe_allow_html=True)

recent_products = get_recent_products(limit=10)

if recent_products:
    for product in recent_products:
        with st.container():
            img_col, info_col = st.columns([1, 4])

            with img_col:
                img_path = product.get("image_path", "")
                if img_path and os.path.exists(img_path):
                    st.image(img_path, width=120)
                else:
                    st.markdown("""
                    <div style="width:120px;height:120px;background:#1e1e2e;
                         border-radius:12px;display:flex;align-items:center;
                         justify-content:center;color:#64748b;font-size:2rem;">
                        📦
                    </div>
                    """, unsafe_allow_html=True)

            with info_col:
                st.markdown(f"**{product['product_name']}**")
                detail_cols = st.columns(4)
                with detail_cols[0]:
                    st.caption(f"📂 {product.get('category', 'N/A')}")
                with detail_cols[1]:
                    price = product.get('price', 0)
                    st.caption(f"💰 ${price:.2f}" if price else "💰 N/A")
                with detail_cols[2]:
                    st.caption(f"📌 {(product.get('pinterest_title', '') or '')[:40]}...")
                with detail_cols[3]:
                    created = product.get('created_at', 'N/A')
                    st.caption(f"🕐 {created}")

            st.divider()
else:
    st.info("No products posted yet. Run the pipeline to start!")

    # Show empty state with helpful info
    st.markdown("""
    ### 🚀 Getting Started

    1. **Configure API keys** — Copy `.env.example` to `.env` and fill in your credentials
    2. **Run the pipeline** — Click "▶️ Run Pipeline Now" in the sidebar, or run `python main.py`
    3. **Start the scheduler** — Run `python scheduler.py` for daily automation
    """)


# ═══════════════════════════════════════════════════════════════
# ROW 4: LOGS TABLE
# ═══════════════════════════════════════════════════════════════
st.markdown("---")
with st.expander("📝 Detailed Posting Logs", expanded=False):
    all_logs = get_recent_logs(limit=50)
    if all_logs:
        df_logs = pd.DataFrame(all_logs)
        cols_to_show = ["posted_at", "platform", "status", "error_msg", "product_id"]
        available_cols = [c for c in cols_to_show if c in df_logs.columns]
        st.dataframe(
            df_logs[available_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "posted_at": st.column_config.DatetimeColumn("Timestamp", format="YYYY-MM-DD HH:mm"),
                "platform": st.column_config.TextColumn("Platform"),
                "status": st.column_config.TextColumn("Status"),
                "error_msg": st.column_config.TextColumn("Error"),
                "product_id": st.column_config.NumberColumn("Product ID"),
            },
        )
    else:
        st.caption("No logs recorded yet.")


# ═══════════════════════════════════════════════════════════════
# FOOTER
# ═══════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown(
    f"""<div style="text-align:center; color:#64748b; font-size:0.8rem; padding:1rem;">
    Affiliate Marketing Business Machine v1.0 • Last refreshed: {datetime.now().strftime('%H:%M:%S')}
    </div>""",
    unsafe_allow_html=True,
)

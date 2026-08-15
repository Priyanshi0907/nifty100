"""
charts.py
==========
Sprint 4 — reusable Plotly chart-builder functions for the dashboard.
Enhanced with a modern Dark Glassmorphism aesthetic and vibrant color palettes.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Color Palette System
BG_COLOR = "rgba(15, 23, 42, 0.4)"
PAPER_COLOR = "rgba(0, 0, 0, 0)"
GRID_COLOR = "rgba(255, 255, 255, 0.07)"
FONT_FAMILY = "Plus Jakarta Sans, Inter, sans-serif"

PRIMARY_INDIGO = "#6366f1"
ACCENT_CYAN = "#06b6d4"
SUCCESS_EMERALD = "#10b981"
WARNING_AMBER = "#f59e0b"
VIOLET_PURPLE = "#a855f7"
ROSE_RED = "#f43f5e"

PALETTE = [
    "#6366f1", "#06b6d4", "#10b981", "#a855f7",
    "#f59e0b", "#ec4899", "#3b82f6", "#14b8a6",
    "#8b5cf6", "#f43f5e", "#10b981", "#64748b"
]


def _apply_glass_theme(fig: go.Figure, title: str = "", height: int = 400) -> go.Figure:
    """Applies unified dark glass theme to any Plotly figure."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(family=FONT_FAMILY, size=15, color="#f1f5f9", weight="bold"),
            x=0, y=0.96,
        ),
        paper_bgcolor=PAPER_COLOR,
        plot_bgcolor=BG_COLOR,
        font=dict(family=FONT_FAMILY, color="#94a3b8", size=12),
        margin=dict(t=50, b=35, l=40, r=25),
        height=height,
        legend=dict(
            bgcolor="rgba(15, 23, 42, 0.6)",
            bordercolor="rgba(255, 255, 255, 0.1)",
            borderwidth=1,
            font=dict(color="#cbd5e1", size=11),
        ),
        hoverlabel=dict(
            bgcolor="#1e293b",
            font_size=12,
            font_family=FONT_FAMILY,
            bordercolor="rgba(255, 255, 255, 0.2)",
        ),
    )
    fig.update_xaxes(
        showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
        tickfont=dict(color="#94a3b8"), title_font=dict(color="#cbd5e1")
    )
    fig.update_yaxes(
        showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
        tickfont=dict(color="#94a3b8"), title_font=dict(color="#cbd5e1")
    )
    return fig


def sector_donut_chart(sector_counts: pd.DataFrame) -> go.Figure:
    """sector_counts: DataFrame with columns ['broad_sector', 'count']."""
    fig = go.Figure(
        data=[go.Pie(
            labels=sector_counts["broad_sector"],
            values=sector_counts["count"],
            hole=0.55,
            marker=dict(colors=PALETTE),
            textinfo="percent+label",
            textposition="outside",
            insidetextorientation="radial",
        )]
    )
    _apply_glass_theme(fig, title="Companies by Sector", height=400)
    fig.update_layout(showlegend=False)
    return fig


def revenue_profit_bar_chart(pl_df: pd.DataFrame) -> go.Figure:
    """10-year (or however many available) Revenue vs Net Profit bar chart."""
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=pl_df["year"], y=pl_df["sales"], name="Revenue (₹ Cr)",
        marker_color=PRIMARY_INDIGO, marker_line=dict(width=0),
    ))
    fig.add_trace(go.Bar(
        x=pl_df["year"], y=pl_df["net_profit"], name="Net Profit (₹ Cr)",
        marker_color=SUCCESS_EMERALD, marker_line=dict(width=0),
    ))
    _apply_glass_theme(fig, title="10-Year Revenue vs Net Profit", height=390)
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.1)
    return fig


def roe_roce_dual_axis_chart(ratios_df: pd.DataFrame) -> go.Figure:
    """ROE and ROCE over time, dual-axis line chart."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=ratios_df["year"], y=ratios_df["return_on_equity_pct"],
        mode="lines+markers", name="ROE %",
        line=dict(color=ACCENT_CYAN, width=3),
        marker=dict(size=7, color=ACCENT_CYAN),
    ))
    fig.add_trace(go.Scatter(
        x=ratios_df["year"], y=ratios_df["return_on_capital_employed_pct"],
        mode="lines+markers", name="ROCE %",
        line=dict(color=VIOLET_PURPLE, width=3),
        marker=dict(size=7, color=VIOLET_PURPLE),
    ))
    _apply_glass_theme(fig, title="ROE vs ROCE Over Time", height=390)
    return fig


def peer_radar_chart(axis_labels, company_values, peer_avg_values, company_label, ref_label) -> go.Figure:
    """8-axis peer comparison radar using graph_objects.Scatterpolar."""
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=company_values + company_values[:1],
        theta=axis_labels + axis_labels[:1],
        fill="toself",
        fillcolor="rgba(99, 102, 241, 0.35)",
        name=company_label,
        line=dict(color=PRIMARY_INDIGO, width=2.5),
    ))
    fig.add_trace(go.Scatterpolar(
        r=peer_avg_values + peer_avg_values[:1],
        theta=axis_labels + axis_labels[:1],
        name=ref_label,
        line=dict(color=WARNING_AMBER, width=2, dash="dash"),
    ))
    fig.update_layout(
        polar=dict(
            bgcolor=BG_COLOR,
            radialaxis=dict(visible=True, range=[0, 100], gridcolor=GRID_COLOR, tickfont=dict(color="#64748b")),
            angularaxis=dict(gridcolor=GRID_COLOR, tickfont=dict(color="#cbd5e1", size=11)),
        ),
        showlegend=True,
        height=450,
    )
    _apply_glass_theme(fig, title=f"Peer Benchmarking: {company_label} vs {ref_label}", height=460)
    return fig


def trend_line_chart(df: pd.DataFrame, metrics: list, ticker: str) -> go.Figure:
    """Multi-metric overlay line chart (up to 3 metrics) with YoY % change annotations."""
    fig = go.Figure()
    colors = [PRIMARY_INDIGO, SUCCESS_EMERALD, WARNING_AMBER, VIOLET_PURPLE]
    
    for idx, metric in enumerate(metrics):
        if metric not in df.columns:
            continue
        color = colors[idx % len(colors)]
        fig.add_trace(go.Scatter(
            x=df["year"], y=df[metric], mode="lines+markers", name=metric,
            line=dict(color=color, width=2.5), marker=dict(size=6),
        ))
        values = df[metric].tolist()
        years = df["year"].tolist()
        for i in range(1, len(values)):
            if values[i - 1] in (None, 0) or pd.isna(values[i - 1]) or pd.isna(values[i]):
                continue
            pct_change = (values[i] - values[i - 1]) / abs(values[i - 1]) * 100
            fig.add_annotation(
                x=years[i], y=values[i], text=f"{pct_change:+.1f}%", showarrow=False,
                yshift=14, font=dict(size=9, color="#94a3b8", family=FONT_FAMILY),
            )
    _apply_glass_theme(fig, title=f"{ticker} — Historical Financial Trends", height=440)
    return fig


def sector_bubble_chart(df: pd.DataFrame) -> go.Figure:
    """X=Revenue, Y=ROE, size=Market Cap, colour=sub_sector."""
    fig = px.scatter(
        df, x="sales", y="return_on_equity_pct", size="market_cap_crore", color="sub_sector",
        hover_name="company_id", size_max=45,
        color_discrete_sequence=PALETTE,
        labels={"sales": "Revenue (₹ Cr)", "return_on_equity_pct": "ROE %", "market_cap_crore": "Market Cap"},
    )
    _apply_glass_theme(fig, title="Sector Universe: Revenue vs ROE (Bubble size = Market Cap)", height=480)
    return fig


def sector_median_kpi_bar_chart(df: pd.DataFrame, metric_col: str, metric_label: str) -> go.Figure:
    """Sector median kpi bar chart."""
    fig = go.Figure(data=[go.Bar(
        x=df["broad_sector"], y=df[metric_col],
        marker=dict(color=df[metric_col], colorscale="Viridis", showscale=False),
    )])
    _apply_glass_theme(fig, title=f"Sector Median {metric_label}", height=400)
    fig.update_xaxes(tickangle=-25)
    return fig


def capital_allocation_treemap(df: pd.DataFrame) -> go.Figure:
    """df: columns ['pattern_label', 'company_id'] — one row per company (latest year)."""
    counts = df.groupby("pattern_label")["company_id"].nunique().reset_index(name="count")
    fig = go.Figure(go.Treemap(
        labels=counts["pattern_label"], parents=[""] * len(counts), values=counts["count"],
        marker=dict(colors=PALETTE[:len(counts)], line=dict(color="rgba(15, 23, 42, 0.8)", width=2)),
        textfont=dict(family=FONT_FAMILY, size=13),
    ))
    _apply_glass_theme(fig, title="Capital Allocation Pattern Distribution (92 Companies)", height=480)
    return fig

"""Plotly charts for the mood log."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import config

COLORS = config.EMOTION_COLORS
ORDER = config.CLASSES


def _empty(msg: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(height=300)
    return fig


def time_share(entries: pd.DataFrame) -> pd.DataFrame:
    """% of time in each emotion (each entry = one equal time slice)."""
    counts = entries["emotion"].value_counts().reindex(ORDER, fill_value=0)
    total = counts.sum()
    pct = (counts / total * 100) if total else counts.astype(float)
    return pd.DataFrame({"emotion": ORDER, "entries": counts.values, "percent": pct.values.round(1)})


def session_summary_pie(entries: pd.DataFrame) -> go.Figure:
    """FR8: % time in each emotion."""
    if entries.empty:
        return _empty("No entries in this session")
    share = time_share(entries)
    share = share[share["entries"] > 0]
    fig = px.pie(
        share, names="emotion", values="entries", color="emotion",
        color_discrete_map=COLORS, hole=0.45,
    )
    fig.update_traces(textinfo="label+percent", sort=False)
    fig.update_layout(height=340, margin=dict(t=20, b=20, l=20, r=20), showlegend=False)
    return fig


def session_summary_bar(entries: pd.DataFrame) -> go.Figure:
    if entries.empty:
        return _empty("No entries in this session")
    share = time_share(entries)
    fig = px.bar(
        share, x="emotion", y="percent", color="emotion", color_discrete_map=COLORS,
        text="percent", category_orders={"emotion": ORDER},
    )
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
    fig.update_layout(height=340, showlegend=False, yaxis_title="% of session", xaxis_title=None,
                      yaxis_range=[0, max(100, share["percent"].max() * 1.15)],
                      margin=dict(t=20, b=20, l=20, r=20))
    return fig


def mood_timeline(entries: pd.DataFrame) -> go.Figure:
    """FR9: emotion over time within a session; marker size = confidence."""
    if entries.empty:
        return _empty("No entries in this session")
    fig = px.scatter(
        entries, x="time", y="emotion", color="emotion", color_discrete_map=COLORS,
        size="confidence", size_max=12, hover_data={"confidence": ":.2f"},
        category_orders={"emotion": ORDER[::-1]},
    )
    fig.add_trace(go.Scatter(
        x=entries["time"], y=entries["emotion"], mode="lines",
        line=dict(color="rgba(150,150,150,0.35)", width=1, shape="hv"),
        showlegend=False, hoverinfo="skip",
    ))
    fig.update_layout(height=340, xaxis_title=None, yaxis_title=None, showlegend=False,
                      margin=dict(t=20, b=20, l=20, r=20))
    return fig


def live_probability_bars(probs, labels=ORDER) -> go.Figure:
    """FR12: all 5 probabilities as bars."""
    fig = go.Figure(go.Bar(
        x=[float(p) * 100 for p in probs], y=list(labels), orientation="h",
        marker_color=[COLORS[l] for l in labels],
        text=[f"{float(p) * 100:.0f}%" for p in probs], textposition="outside",
    ))
    fig.update_layout(height=230, xaxis_range=[0, 110], xaxis_visible=False,
                      yaxis=dict(autorange="reversed"), margin=dict(t=5, b=5, l=5, r=5))
    return fig


def daily_history(entries: pd.DataFrame) -> tuple[go.Figure, pd.DataFrame]:
    """FR11: stacked share per day + table with the dominant mood per day."""
    if entries.empty:
        return _empty("No mood entries yet"), pd.DataFrame()
    df = entries.copy()
    df["day"] = df["time"].dt.date
    counts = df.groupby(["day", "emotion"]).size().unstack(fill_value=0).reindex(columns=ORDER, fill_value=0)
    pct = counts.div(counts.sum(axis=1), axis=0) * 100
    long = pct.reset_index().melt(id_vars="day", var_name="emotion", value_name="percent")
    fig = px.bar(long, x="day", y="percent", color="emotion", color_discrete_map=COLORS,
                 category_orders={"emotion": ORDER})
    fig.update_layout(height=380, barmode="stack", xaxis_title=None, yaxis_title="% of logged time",
                      legend_title=None, margin=dict(t=20, b=20, l=20, r=20))
    fig.update_xaxes(type="category")
    table = pd.DataFrame({
        "day": counts.index,
        "dominant_mood": counts.idxmax(axis=1).values,
        "share_%": pct.max(axis=1).round(1).values,
        "minutes_logged": (counts.sum(axis=1) * config.LOG_INTERVAL_SECONDS / 60).round(1).values,
    }).sort_values("day", ascending=False)
    return fig, table

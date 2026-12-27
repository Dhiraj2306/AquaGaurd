"""Historical analytics, KPI computation, and CSV export helpers for Hydronex."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from database.repository import HydronexRepository


class AnalyticsService:
    """Computes aggregated KPIs and time-series DataFrames from SQLite history."""

    def __init__(self, repo: HydronexRepository) -> None:
        self.repo = repo

    def get_water_cost_per_kl(self) -> float:
        try:
            return float(self.repo.get_settings().get("water_cost_per_kl", 1.80))
        except (TypeError, ValueError):
            return 1.80

    @staticmethod
    def _since_iso(hours_back: int | None) -> str | None:
        if hours_back is None or hours_back <= 0:
            return None
        return (datetime.now() - timedelta(hours=hours_back)).strftime("%Y-%m-%d %H:%M:%S")

    def get_balance_timeseries(
        self,
        limit_batches: int = 200,
        road_id: int | None = None,
        hours_back: int | None = None,
    ) -> pd.DataFrame:
        """Return per-batch mass balance time series as a DataFrame."""
        since = self._since_iso(hours_back)
        rows = self.repo.get_readings_history(
            limit_batches=limit_batches, road_id=road_id, since=since
        )
        if not rows:
            return pd.DataFrame(
                columns=[
                    "batch_id",
                    "timestamp",
                    "inlet_lpm",
                    "consumed_lpm",
                    "outlet_lpm",
                    "loss_lpm",
                    "loss_pct",
                    "is_injected_leak",
                ]
            )

        buckets: dict[str, dict[str, Any]] = {}
        for r in rows:
            b_id = r["batch_id"]
            if b_id not in buckets:
                buckets[b_id] = {
                    "batch_id": b_id,
                    "timestamp": r["timestamp"],
                    "inlet_lpm": 0.0,
                    "consumed_lpm": 0.0,
                    "outlet_lpm": 0.0,
                    "is_injected_leak": 0,
                }
            flow = float(r["flow_rate_lpm"])
            s_type = r["sensor_type"]
            if s_type == "inlet":
                buckets[b_id]["inlet_lpm"] += flow
            elif s_type == "building":
                buckets[b_id]["consumed_lpm"] += flow
            elif s_type == "outlet":
                buckets[b_id]["outlet_lpm"] += flow
            if r.get("is_injected_leak"):
                buckets[b_id]["is_injected_leak"] = 1

        records = list(buckets.values())
        for rec in records:
            inlet = rec["inlet_lpm"]
            loss = inlet - (rec["consumed_lpm"] + rec["outlet_lpm"])
            rec["loss_lpm"] = round(loss, 2)
            rec["loss_pct"] = round((loss / inlet * 100.0) if inlet > 0 else 0.0, 2)
            rec["inlet_lpm"] = round(inlet, 2)
            rec["consumed_lpm"] = round(rec["consumed_lpm"], 2)
            rec["outlet_lpm"] = round(rec["outlet_lpm"], 2)

        df = pd.DataFrame(records)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def get_road_comparison(
        self, limit_batches: int = 200, hours_back: int | None = None
    ) -> pd.DataFrame:
        """Return average and peak balance metrics grouped by road."""
        since = self._since_iso(hours_back)
        rows = self.repo.get_readings_history(limit_batches=limit_batches, since=since)
        if not rows:
            return pd.DataFrame(
                columns=[
                    "road_code",
                    "road_name",
                    "avg_inlet_lpm",
                    "avg_consumed_lpm",
                    "avg_outlet_lpm",
                    "avg_loss_lpm",
                    "avg_loss_pct",
                    "peak_loss_lpm",
                    "leak_events",
                ]
            )

        per_batch_road: dict[tuple[str, int], dict[str, Any]] = {}
        for r in rows:
            key = (r["batch_id"], int(r["road_id"]))
            if key not in per_batch_road:
                per_batch_road[key] = {
                    "road_id": int(r["road_id"]),
                    "road_code": r["road_code"],
                    "road_name": r["road_name"],
                    "inlet": 0.0,
                    "consumed": 0.0,
                    "outlet": 0.0,
                }
            flow = float(r["flow_rate_lpm"])
            if r["sensor_type"] == "inlet":
                per_batch_road[key]["inlet"] += flow
            elif r["sensor_type"] == "building":
                per_batch_road[key]["consumed"] += flow
            elif r["sensor_type"] == "outlet":
                per_batch_road[key]["outlet"] += flow

        agg: dict[int, dict[str, list[float] | str]] = defaultdict(
            lambda: {
                "road_code": "",
                "road_name": "",
                "inlet": [],
                "consumed": [],
                "outlet": [],
                "loss": [],
                "loss_pct": [],
            }
        )
        for item in per_batch_road.values():
            rid = item["road_id"]
            inlet = item["inlet"]
            loss = inlet - (item["consumed"] + item["outlet"])
            loss_pct = (loss / inlet * 100.0) if inlet > 0 else 0.0
            agg[rid]["road_code"] = item["road_code"]
            agg[rid]["road_name"] = item["road_name"]
            agg[rid]["inlet"].append(inlet)  # type: ignore[union-attr]
            agg[rid]["consumed"].append(item["consumed"])  # type: ignore[union-attr]
            agg[rid]["outlet"].append(item["outlet"])  # type: ignore[union-attr]
            agg[rid]["loss"].append(loss)  # type: ignore[union-attr]
            agg[rid]["loss_pct"].append(loss_pct)  # type: ignore[union-attr]

        leak_counts: dict[int, int] = defaultdict(int)
        for ev in self.repo.list_leak_events(limit=1000, since=since):
            if ev["severity"] in ("minor", "moderate", "critical"):
                leak_counts[int(ev["road_id"])] += 1

        records: list[dict[str, Any]] = []
        for rid, vals in agg.items():
            losses = vals["loss"]  # type: ignore[assignment]
            inlets = vals["inlet"]  # type: ignore[assignment]
            consumed = vals["consumed"]  # type: ignore[assignment]
            outlets = vals["outlet"]  # type: ignore[assignment]
            pcts = vals["loss_pct"]  # type: ignore[assignment]
            n = max(1, len(losses))
            records.append(
                {
                    "road_code": vals["road_code"],
                    "road_name": vals["road_name"],
                    "avg_inlet_lpm": round(sum(inlets) / n, 2),
                    "avg_consumed_lpm": round(sum(consumed) / n, 2),
                    "avg_outlet_lpm": round(sum(outlets) / n, 2),
                    "avg_loss_lpm": round(sum(losses) / n, 2),
                    "avg_loss_pct": round(sum(pcts) / n, 2),
                    "peak_loss_lpm": round(max(losses), 2),
                    "leak_events": leak_counts.get(rid, 0),
                }
            )
        return pd.DataFrame(records).sort_values("road_code").reset_index(drop=True)

    def get_hourly_profile(
        self, limit_batches: int = 200, road_id: int | None = None
    ) -> pd.DataFrame:
        """Compute average inlet, consumption, and loss by hour of day (0-23)."""
        ts_df = self.get_balance_timeseries(limit_batches=limit_batches, road_id=road_id)
        if ts_df.empty:
            return pd.DataFrame(
                columns=["hour", "inlet_lpm", "consumed_lpm", "outlet_lpm", "loss_lpm"]
            )
        ts_df["hour"] = ts_df["timestamp"].dt.hour
        grouped = (
            ts_df.groupby("hour", as_index=False)[
                ["inlet_lpm", "consumed_lpm", "outlet_lpm", "loss_lpm"]
            ]
            .mean()
            .round(2)
        )
        return grouped.sort_values("hour").reset_index(drop=True)

    def get_kpis(
        self, limit_batches: int = 200, road_id: int | None = None, hours_back: int | None = None
    ) -> dict[str, Any]:
        """Compute summary KPIs for the analytics dashboard."""
        ts_df = self.get_balance_timeseries(
            limit_batches=limit_batches, road_id=road_id, hours_back=hours_back
        )
        since = self._since_iso(hours_back)
        events = self.repo.list_leak_events(limit=1000, road_id=road_id, since=since)
        cost_per_kl = self.get_water_cost_per_kl()

        if ts_df.empty:
            return {
                "samples": 0,
                "total_inlet_l_est": 0.0,
                "total_loss_l_est": 0.0,
                "avg_loss_lpm": 0.0,
                "nrw_pct": 0.0,
                "est_cost_loss": 0.0,
                "leak_event_count": len(events),
                "critical_events": 0,
                "peak_loss_lpm": 0.0,
            }

        # Approximate volume assuming each batch represents ~60 min of monitoring
        total_inlet_l = float(ts_df["inlet_lpm"].sum() * 60.0)
        positive_loss_lpm = ts_df["loss_lpm"].clip(lower=0.0)
        total_loss_l = float(positive_loss_lpm.sum() * 60.0)
        nrw_pct = (total_loss_l / total_inlet_l * 100.0) if total_inlet_l > 0 else 0.0
        est_cost = (total_loss_l / 1000.0) * cost_per_kl

        critical_events = sum(1 for e in events if e["severity"] == "critical")
        return {
            "samples": int(len(ts_df)),
            "total_inlet_l_est": round(total_inlet_l, 0),
            "total_loss_l_est": round(total_loss_l, 0),
            "avg_loss_lpm": round(float(ts_df["loss_lpm"].mean()), 2),
            "nrw_pct": round(nrw_pct, 2),
            "est_cost_loss": round(est_cost, 2),
            "leak_event_count": len(events),
            "critical_events": critical_events,
            "peak_loss_lpm": round(float(ts_df["loss_lpm"].max()), 2),
        }

    def export_leak_events_df(
        self, road_id: int | None = None, since: str | None = None
    ) -> pd.DataFrame:
        rows = self.repo.list_leak_events(limit=2000, road_id=road_id, since=since)
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)

    def export_tickets_df(self) -> pd.DataFrame:
        rows = self.repo.list_tickets()
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)


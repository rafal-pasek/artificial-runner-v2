from datetime import date, datetime, timedelta, timezone
from app.models.schemas import WeekSummary, IntensityDistribution


def week_start(d: datetime | date) -> date:
    """Return the Monday of the week containing d (UTC-aligned)."""
    if isinstance(d, datetime):
        d = d.date()
    weekday = d.weekday()  # Monday=0
    return d - timedelta(days=weekday)


def classify_effort(avg_hr: float | None) -> str:
    if avg_hr is None:
        return "moderate"
    if avg_hr < 140:
        return "easy"
    if avg_hr < 165:
        return "moderate"
    return "hard"


def summarize_weeks(activities: list[dict], weeks_back: int = 8) -> list[WeekSummary]:
    """Bucket activities into weekly summaries."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=weeks_back * 7)

    # Filter to runs within the window
    runs = [
        a for a in activities
        if a.get("type") == "Run"
        and a.get("start_date") is not None
        and (
            a["start_date"].replace(tzinfo=timezone.utc) if a["start_date"].tzinfo is None else a["start_date"]
        ) >= cutoff
    ]

    # Bucket by week
    buckets: dict[date, list[dict]] = {}
    for r in runs:
        ws = week_start(r["start_date"])
        buckets.setdefault(ws, []).append(r)

    summaries = []
    for ws in sorted(buckets.keys()):
        week_runs = buckets[ws]
        total_km = round(sum(r["distance_m"] / 1000 for r in week_runs), 1)
        total_min = round(sum(r["moving_time_sec"] / 60 for r in week_runs))

        paces = [r["avg_pace_sek_km"] for r in week_runs if r.get("avg_pace_sek_km")]
        avg_pace = round(sum(paces) / len(paces)) if paces else None

        hrs = [r["avg_heart_rate"] for r in week_runs if r.get("avg_heart_rate")]
        avg_hr = round(sum(hrs) / len(hrs)) if hrs else None

        efforts = [classify_effort(r.get("avg_heart_rate")) for r in week_runs]
        total = len(efforts) or 1
        dist = IntensityDistribution(
            easy=round(efforts.count("easy") / total * 100),
            moderate=round(efforts.count("moderate") / total * 100),
            hard=round(efforts.count("hard") / total * 100),
        )

        elev = round(sum(r.get("total_elevation_m", 0) for r in week_runs))
        vert_rate = None
        if total_min > 0:
            vert_rate = round(elev / (total_min / 60), 1)

        summaries.append(WeekSummary(
            week_start=ws,
            total_distance_km=total_km,
            total_duration_min=total_min,
            run_count=len(week_runs),
            avg_pace_sek_km=avg_pace,
            avg_heart_rate=avg_hr,
            intensity_distribution=dist,
            elevation_m=elev,
            avg_vert_rate_m_hr=vert_rate,
        ))

    return summaries


def rolling_avg_km(weeks: list[WeekSummary], n: int = 4) -> float:
    if not weeks:
        return 0
    last_n = weeks[-n:]
    return round(sum(w.total_distance_km for w in last_n) / len(last_n), 1)


def acwr(weeks: list[WeekSummary]) -> float:
    if not weeks:
        return 1.0
    acute = weeks[-1].total_distance_km
    chronic = rolling_avg_km(weeks, 4)
    if chronic == 0:
        return 1.0
    return round(acute / chronic, 2)


def estimate_vdot(weeks: list[WeekSummary]) -> float | None:
    for w in reversed(weeks):
        if w.avg_pace_sek_km and w.avg_heart_rate:
            pace_min_km = w.avg_pace_sek_km / 60
            hr_ratio = w.avg_heart_rate / 180
            raw_vdot = 80 / (pace_min_km * hr_ratio)
            return round(min(85, max(20, raw_vdot)))
    return None

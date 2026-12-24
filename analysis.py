"""Data loading and analysis helpers for the Spotify Wrapped dashboard."""

from pathlib import Path
import pandas as pd

DATA_PATH = Path(__file__).parent / "data" / "spotify_history.csv"


def load_data(source=DATA_PATH, timezone: str = "UTC") -> pd.DataFrame:
    """Load and enrich the Spotify streaming history dataset."""
    df = pd.read_csv(source)
    df["ts"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(timezone)
    df["year"] = df["ts"].dt.year
    df["month"] = df["ts"].dt.month
    df["month_name"] = df["ts"].dt.strftime("%b")
    df["day_of_week"] = df["ts"].dt.day_name()
    df["hour"] = df["ts"].dt.hour
    df["minutes_played"] = df["ms_played"] / 60_000.0
    df["hours_played"] = df["ms_played"] / 3_600_000.0
    df["skipped"] = df["skipped"].astype(bool)
    df["shuffle"] = df["shuffle"].astype(bool)
    return df


def get_summary_kpis(df: pd.DataFrame, year: int) -> dict:
    """Return high-level KPIs for the selected year."""
    yr_df = df[df["year"] == year]
    return {
        "total_streams": len(yr_df),
        "total_hours": yr_df["hours_played"].sum(),
        "unique_artists": yr_df["artist_name"].nunique(),
        "unique_tracks": yr_df["track_name"].nunique(),
        "skip_rate": yr_df["skipped"].mean() * 100 if len(yr_df) else 0.0,
    }


def get_top_artists(df: pd.DataFrame, year: int, top_n: int = 10) -> tuple[pd.DataFrame, dict]:
    """Return top N artists for `year` and a comparison with `year - 1`."""
    yr_df = df[df["year"] == year]
    prev_df = df[df["year"] == (year - 1)]

    top_curr = (
        yr_df.groupby("artist_name", as_index=False)
        .agg(streams=("track_name", "count"), hours=("hours_played", "sum"))
        .sort_values(["hours", "streams"], ascending=False)
        .head(top_n)
    )

    top_prev = (
        prev_df.groupby("artist_name", as_index=False)
        .agg(streams=("track_name", "count"), hours=("hours_played", "sum"))
        .sort_values(["hours", "streams"], ascending=False)
    )

    curr_winner = top_curr.iloc[0]["artist_name"] if not top_curr.empty else None
    prev_winner = top_prev.iloc[0]["artist_name"] if not top_prev.empty else None

    comparison = {
        "current_year": year,
        "previous_year": year - 1,
        "current_top_artist": curr_winner,
        "previous_top_artist": prev_winner,
        "same_as_last_year": curr_winner is not None and curr_winner == prev_winner,
    }
    return top_curr, comparison


def get_top_songs(df: pd.DataFrame, year: int, top_n: int = 10) -> pd.DataFrame:
    """Return top N most-played songs for `year` with skip counts and skip rates."""
    yr_df = df[df["year"] == year]
    songs = (
        yr_df.groupby(["track_name", "artist_name"], as_index=False)
        .agg(
            streams=("ts", "count"),
            minutes=("minutes_played", "sum"),
            skips=("skipped", "sum"),
            uri=("spotify_track_uri", "first"),
        )
        .sort_values(["streams", "minutes"], ascending=False)
        .head(top_n)
    )
    songs["skip_rate_pct"] = (songs["skips"] / songs["streams"]) * 100
    songs["spotify_url"] = songs["uri"].astype(str).apply(
        lambda u: f"https://open.spotify.com/track/{u.split(':')[-1]}" if ":" in u else ""
    )
    return songs


def get_listening_by_hour(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Return listening minutes and stream counts by hour of day (UTC)."""
    yr_df = df[df["year"] == year]
    hourly = (
        yr_df.groupby("hour", as_index=False)
        .agg(streams=("ts", "count"), hours=("hours_played", "sum"))
        .sort_values("hour")
    )
    return hourly


def get_listening_heatmap(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Return day-of-week x hour matrix of streams for `year`."""
    yr_df = df[df["year"] == year]
    day_order = [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    ]
    pivot = (
        yr_df.pivot_table(
            index="day_of_week",
            columns="hour",
            values="ts",
            aggfunc="count",
            fill_value=0,
        )
        .reindex(day_order)
    )
    return pivot


def get_discovery_vs_replay(df: pd.DataFrame, year: int) -> tuple[dict, pd.DataFrame]:
    """Compare streams of newly discovered artists vs. returning favorites in `year`."""
    prior_artists = set(df[df["year"] < year]["artist_name"].unique())
    yr_df = df[df["year"] == year].copy()
    yr_df["artist_type"] = yr_df["artist_name"].apply(
        lambda a: "Returning Favorite" if a in prior_artists else "New Discovery"
    )

    summary_counts = yr_df["artist_type"].value_counts().to_dict()
    total = len(yr_df)
    new_streams = summary_counts.get("New Discovery", 0)
    replay_streams = summary_counts.get("Returning Favorite", 0)

    summary = {
        "new_streams": new_streams,
        "replay_streams": replay_streams,
        "new_pct": (new_streams / total * 100) if total else 0.0,
        "replay_pct": (replay_streams / total * 100) if total else 0.0,
        "new_unique_artists": yr_df[yr_df["artist_type"] == "New Discovery"]["artist_name"].nunique(),
        "replay_unique_artists": yr_df[yr_df["artist_type"] == "Returning Favorite"]["artist_name"].nunique(),
    }

    monthly = (
        yr_df.groupby(["month", "month_name", "artist_type"], as_index=False)
        .agg(streams=("ts", "count"))
        .sort_values("month")
    )
    return summary, monthly


def get_top_albums(df: pd.DataFrame, year: int, top_n: int = 10) -> pd.DataFrame:
    """Return top N most-played albums for `year`."""
    yr_df = df[df["year"] == year]
    return (
        yr_df.groupby(["album_name", "artist_name"], as_index=False)
        .agg(streams=("ts", "count"), hours=("hours_played", "sum"))
        .sort_values(["hours", "streams"], ascending=False)
        .head(top_n)
    )


def get_listening_personality(df: pd.DataFrame, year: int) -> dict:
    """Derive listening behavior stats and a Wrapped-style persona for `year`."""
    yr_df = df[df["year"] == year]
    if yr_df.empty:
        return {}

    shuffle_pct = yr_df["shuffle"].mean() * 100
    skip_pct = yr_df["skipped"].mean() * 100
    top_platform = yr_df["platform"].mode().iloc[0] if not yr_df["platform"].mode().empty else "Unknown"
    top_reason_end = (
        yr_df["reason_end"].dropna().mode().iloc[0]
        if not yr_df["reason_end"].dropna().empty
        else "Unknown"
    )
    platform_counts = yr_df["platform"].value_counts().reset_index()
    platform_counts.columns = ["platform", "streams"]

    if shuffle_pct >= 65 and skip_pct >= 25:
        persona = "The Restless Shuffler"
        desc = "High shuffle rate and quick skips — always chasing the next vibe."
    elif shuffle_pct >= 65:
        persona = "The Chaos Curator"
        desc = "You live on shuffle, letting fate pick the soundtrack."
    elif skip_pct < 15:
        persona = "The Album Purist"
        desc = "Low skip rate — you let tracks and albums play through."
    else:
        persona = "The Balanced Listener"
        desc = "A steady mix of intentional plays, skips, and favorites."

    return {
        "persona": persona,
        "description": desc,
        "shuffle_pct": shuffle_pct,
        "skip_pct": skip_pct,
        "top_platform": top_platform,
        "top_reason_end": top_reason_end,
        "platform_breakdown": platform_counts,
    }


def get_multi_year_trends(df: pd.DataFrame) -> pd.DataFrame:
    """Return yearly listening hours, streams, skip rate, and #1 artist across all years."""
    yearly = (
        df.groupby("year", as_index=False)
        .agg(
            streams=("ts", "count"),
            hours=("hours_played", "sum"),
            skip_rate_pct=("skipped", lambda s: s.mean() * 100),
        )
        .sort_values("year")
    )
    top_by_year = (
        df.groupby(["year", "artist_name"], as_index=False)["hours_played"]
        .sum()
        .sort_values(["year", "hours_played"], ascending=[True, False])
        .drop_duplicates("year")
        .rename(columns={"artist_name": "top_artist"})
    )
    return yearly.merge(top_by_year[["year", "top_artist"]], on="year", how="left")


def get_streaks_and_peak_day(df: pd.DataFrame, year: int) -> dict:
    """Return longest consecutive listening streak (days) and peak listening day in `year`."""
    yr_df = df[df["year"] == year].copy()
    if yr_df.empty:
        return {"longest_streak_days": 0, "peak_date": None, "peak_hours": 0.0, "active_days": 0}

    yr_df["date"] = yr_df["ts"].dt.date
    daily = yr_df.groupby("date", as_index=False).agg(hours=("hours_played", "sum"), streams=("ts", "count"))
    peak_row = daily.sort_values("hours", ascending=False).iloc[0]

    dates = sorted(daily["date"].unique())
    longest = 1
    current = 1
    for i in range(1, len(dates)):
        if (dates[i] - dates[i - 1]).days == 1:
            current += 1
            longest = max(longest, current)
        else:
            current = 1

    return {
        "longest_streak_days": longest,
        "peak_date": str(peak_row["date"]),
        "peak_hours": float(peak_row["hours"]),
        "peak_streams": int(peak_row["streams"]),
        "active_days": len(dates),
    }


def get_playback_behavior(df: pd.DataFrame, year: int) -> dict:
    """Return platform, reason_start, and reason_end breakdowns for `year`."""
    yr_df = df[df["year"] == year]
    platforms = yr_df["platform"].value_counts().reset_index()
    platforms.columns = ["platform", "streams"]

    starts = yr_df["reason_start"].fillna("unknown").value_counts().head(8).reset_index()
    starts.columns = ["reason_start", "streams"]

    ends = yr_df["reason_end"].fillna("unknown").value_counts().head(8).reset_index()
    ends.columns = ["reason_end", "streams"]

    return {"platforms": platforms, "reason_start": starts, "reason_end": ends}


def get_artist_deep_dive(df: pd.DataFrame, artist_name: str) -> dict:
    """Return all-time stats, yearly trend, and top tracks for a single artist."""
    adf = df[df["artist_name"] == artist_name]
    if adf.empty:
        return {}

    yearly = (
        adf.groupby("year", as_index=False)
        .agg(streams=("ts", "count"), hours=("hours_played", "sum"))
        .sort_values("year")
    )
    peak_year = int(yearly.sort_values("hours", ascending=False).iloc[0]["year"])
    top_tracks = (
        adf.groupby("track_name", as_index=False)
        .agg(streams=("ts", "count"), minutes=("minutes_played", "sum"), skips=("skipped", "sum"))
        .sort_values("streams", ascending=False)
        .head(10)
    )
    top_tracks["skip_rate_pct"] = (top_tracks["skips"] / top_tracks["streams"]) * 100

    return {
        "first_heard": str(adf["ts"].min().date()),
        "total_streams": len(adf),
        "total_hours": float(adf["hours_played"].sum()),
        "peak_year": peak_year,
        "yearly": yearly,
        "top_tracks": top_tracks,
    }

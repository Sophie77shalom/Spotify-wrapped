"""Spotify Wrapped — Maven Music Challenge Streamlit Dashboard."""

import plotly.express as px
import streamlit as st

from analysis import (
    get_artist_deep_dive,
    get_discovery_vs_replay,
    get_listening_by_hour,
    get_listening_heatmap,
    get_listening_personality,
    get_multi_year_trends,
    get_playback_behavior,
    get_streaks_and_peak_day,
    get_summary_kpis,
    get_top_albums,
    get_top_artists,
    get_top_songs,
    load_data,
)

SPOTIFY_GREEN = "#1DB954"
SPOTIFY_DARK = "#121212"
SPOTIFY_CARD = "#1E1E1E"
ACCENT_PURPLE = "#9B5DE5"

st.set_page_config(
    page_title="Spotify Wrapped | Maven Music Challenge",
    page_icon="🎧",
    layout="wide",
)

st.markdown(
    f"""
    <style>
    .stApp {{
        background-color: {SPOTIFY_DARK};
        color: #FFFFFF;
    }}
    div[data-testid="stMetric"] {{
        background-color: {SPOTIFY_CARD};
        padding: 16px;
        border-radius: 12px;
        border-left: 4px solid {SPOTIFY_GREEN};
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_cached_data(uploaded_bytes, timezone: str):
    if uploaded_bytes is not None:
        import io
        return load_data(io.BytesIO(uploaded_bytes), timezone=timezone)
    return load_data(timezone=timezone)


TIMEZONES = [
    "UTC",
    "America/New_York",
    "America/Chicago",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Asia/Riyadh",
    "Asia/Tokyo",
    "Australia/Sydney",
]

with st.sidebar:
    st.title("🎧 Wrapped Controls")
    uploaded_file = st.file_uploader("Upload your own CSV (optional)", type=["csv"])
    selected_tz = st.selectbox("Timezone", TIMEZONES, index=0)

uploaded_bytes = uploaded_file.getvalue() if uploaded_file is not None else None
df = load_cached_data(uploaded_bytes, selected_tz)
available_years = sorted(df["year"].unique(), reverse=True)

with st.sidebar:
    selected_year = st.selectbox("Select Year", available_years, index=0)
    top_n = st.slider("Top N Items", min_value=5, max_value=20, value=10)
    st.caption(f"Timestamps shown in **{selected_tz}**.")

st.title(f"🟢 Your {selected_year} Spotify Wrapped")
st.markdown("Built for the **Maven Music Challenge** using your extended streaming history.")

# --- KPIs ---
kpis = get_summary_kpis(df, selected_year)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Streams", f"{kpis['total_streams']:,}")
c2.metric("Hours Listened", f"{kpis['total_hours']:,.1f} hrs")
c3.metric("Unique Artists", f"{kpis['unique_artists']:,}")
c4.metric("Unique Tracks", f"{kpis['unique_tracks']:,}")
c5.metric("Overall Skip Rate", f"{kpis['skip_rate']:.1f}%")

st.divider()

# --- 1. Top Artist: This Year vs Last Year ---
st.header("1. Top Artists — This Year vs. Last Year")
top_artists, artist_cmp = get_top_artists(df, selected_year, top_n=top_n)

if artist_cmp["current_top_artist"]:
    if artist_cmp["previous_top_artist"] is None:
        st.info(
            f"Your #1 artist in **{selected_year}** was **{artist_cmp['current_top_artist']}** "
            f"(no data available for {artist_cmp['previous_year']})."
        )
    elif artist_cmp["same_as_last_year"]:
        st.success(
            f"**{artist_cmp['current_top_artist']}** defended the crown! "
            f"They were your #1 artist in both **{selected_year}** and **{artist_cmp['previous_year']}**."
        )
    else:
        st.info(
            f"New #1! In **{selected_year}**, **{artist_cmp['current_top_artist']}** took the top spot, "
            f"replacing **{artist_cmp['previous_top_artist']}** from **{artist_cmp['previous_year']}**."
        )

fig_artists = px.bar(
    top_artists.sort_values("hours", ascending=True),
    x="hours",
    y="artist_name",
    orientation="h",
    text=top_artists.sort_values("hours", ascending=True)["hours"].map(lambda h: f"{h:.1f} hrs"),
    color_discrete_sequence=[SPOTIFY_GREEN],
    labels={"hours": "Hours Played", "artist_name": "Artist"},
    title=f"Top {top_n} Artists by Listening Time ({selected_year})",
)
fig_artists.update_layout(
    template="plotly_dark",
    paper_bgcolor=SPOTIFY_DARK,
    plot_bgcolor=SPOTIFY_DARK,
    yaxis_title="",
)
st.plotly_chart(fig_artists, use_container_width=True)

st.divider()

# --- 2. Top Songs & Skip Rates ---
st.header("2. Most Played Songs & Skip Rates")
top_songs = get_top_songs(df, selected_year, top_n=top_n)
top_songs_display = top_songs.copy()
top_songs_display["label"] = top_songs_display["track_name"] + " — " + top_songs_display["artist_name"]

col_chart, col_table = st.columns([3, 2])
with col_chart:
    fig_songs = px.bar(
        top_songs_display.sort_values("streams", ascending=True),
        x="streams",
        y="label",
        orientation="h",
        color="skip_rate_pct",
        color_continuous_scale=["#1DB954", "#F4D35E", "#EE6C4D"],
        labels={"streams": "Total Plays", "label": "Track", "skip_rate_pct": "Skip Rate (%)"},
        title=f"Top {top_n} Tracks Colored by Skip Rate ({selected_year})",
    )
    fig_songs.update_layout(
        template="plotly_dark",
        paper_bgcolor=SPOTIFY_DARK,
        plot_bgcolor=SPOTIFY_DARK,
        yaxis_title="",
    )
    st.plotly_chart(fig_songs, use_container_width=True)

with col_table:
    st.subheader("Track Breakdown")
    st.dataframe(
        top_songs[["track_name", "artist_name", "streams", "skips", "skip_rate_pct", "spotify_url"]].rename(
            columns={
                "track_name": "Track",
                "artist_name": "Artist",
                "streams": "Plays",
                "skips": "Skips",
                "skip_rate_pct": "Skip %",
                "spotify_url": "Listen",
            }
        ),
        hide_index=True,
        use_container_width=True,
        column_config={
            "Skip %": st.column_config.NumberColumn(format="%.1f%%"),
            "Listen": st.column_config.LinkColumn("Listen", display_text="Open in Spotify"),
        },
    )

st.divider()

# --- 3. Time of Day Listening ---
st.header("3. When Do You Listen?")
hourly = get_listening_by_hour(df, selected_year)
heatmap_df = get_listening_heatmap(df, selected_year)

col_hour, col_heat = st.columns(2)
with col_hour:
    fig_hour = px.bar(
        hourly,
        x="hour",
        y="streams",
        color_discrete_sequence=[SPOTIFY_GREEN],
        labels={"hour": "Hour of Day (UTC)", "streams": "Streams"},
        title=f"Streams by Hour of Day ({selected_year})",
    )
    fig_hour.update_layout(
        template="plotly_dark",
        paper_bgcolor=SPOTIFY_DARK,
        plot_bgcolor=SPOTIFY_DARK,
        xaxis=dict(dtick=2),
    )
    st.plotly_chart(fig_hour, use_container_width=True)

with col_heat:
    fig_heat = px.imshow(
        heatmap_df,
        color_continuous_scale="Greens",
        labels=dict(x="Hour of Day (UTC)", y="Day of Week", color="Streams"),
        title=f"Listening Heatmap ({selected_year})",
        aspect="auto",
    )
    fig_heat.update_layout(
        template="plotly_dark",
        paper_bgcolor=SPOTIFY_DARK,
        plot_bgcolor=SPOTIFY_DARK,
    )
    st.plotly_chart(fig_heat, use_container_width=True)

st.divider()

# --- 4. New Artists vs. Replaying Favorites ---
st.header("4. Exploring New Artists vs. Replaying Favorites")
disc_summary, disc_monthly = get_discovery_vs_replay(df, selected_year)

d1, d2, d3, d4 = st.columns(4)
d1.metric("New Discovery Streams", f"{disc_summary['new_streams']:,}", f"{disc_summary['new_pct']:.1f}%")
d2.metric("Returning Favorite Streams", f"{disc_summary['replay_streams']:,}", f"{disc_summary['replay_pct']:.1f}%")
d3.metric("New Artists Discovered", f"{disc_summary['new_unique_artists']:,}")
d4.metric("Returning Artists", f"{disc_summary['replay_unique_artists']:,}")

col_pie, col_month = st.columns([2, 3])
with col_pie:
    fig_pie = px.pie(
        names=["New Discovery", "Returning Favorite"],
        values=[disc_summary["new_streams"], disc_summary["replay_streams"]],
        hole=0.55,
        color_discrete_sequence=[ACCENT_PURPLE, SPOTIFY_GREEN],
        title=f"Discovery vs. Replay Share ({selected_year})",
    )
    fig_pie.update_layout(template="plotly_dark", paper_bgcolor=SPOTIFY_DARK)
    st.plotly_chart(fig_pie, use_container_width=True)

with col_month:
    fig_month = px.bar(
        disc_monthly,
        x="month_name",
        y="streams",
        color="artist_type",
        barmode="stack",
        color_discrete_map={"New Discovery": ACCENT_PURPLE, "Returning Favorite": SPOTIFY_GREEN},
        labels={"month_name": "Month", "streams": "Streams", "artist_type": "Type"},
        title=f"Monthly Discovery vs. Replay ({selected_year})",
    )
    fig_month.update_layout(template="plotly_dark", paper_bgcolor=SPOTIFY_DARK, plot_bgcolor=SPOTIFY_DARK)
    st.plotly_chart(fig_month, use_container_width=True)

st.divider()

# --- 5. Top Albums ---
st.header("5. Top Albums")
top_albums = get_top_albums(df, selected_year, top_n=top_n)
top_albums["label"] = top_albums["album_name"] + " — " + top_albums["artist_name"]
fig_albums = px.bar(
    top_albums.sort_values("hours", ascending=True),
    x="hours",
    y="label",
    orientation="h",
    text=top_albums.sort_values("hours", ascending=True)["hours"].map(lambda h: f"{h:.1f} hrs"),
    color_discrete_sequence=[ACCENT_PURPLE],
    labels={"hours": "Hours Played", "label": "Album"},
    title=f"Top {top_n} Albums ({selected_year})",
)
fig_albums.update_layout(
    template="plotly_dark",
    paper_bgcolor=SPOTIFY_DARK,
    plot_bgcolor=SPOTIFY_DARK,
    yaxis_title="",
)
st.plotly_chart(fig_albums, use_container_width=True)

st.divider()

# --- 6. Listening Personality & Streaks ---
st.header("6. Your Listening Personality & Streaks")
personality = get_listening_personality(df, selected_year)
streaks = get_streaks_and_peak_day(df, selected_year)

col_pers, col_strk = st.columns(2)
with col_pers:
    if personality:
        st.subheader(f"🎭 {personality['persona']}")
        st.write(personality["description"])
        p1, p2, p3 = st.columns(3)
        p1.metric("Shuffle Rate", f"{personality['shuffle_pct']:.1f}%")
        p2.metric("Top Platform", str(personality["top_platform"]).title())
        p3.metric("Top End Reason", str(personality["top_reason_end"]))

with col_strk:
    st.subheader("🔥 Streaks & Peak Day")
    s1, s2, s3 = st.columns(3)
    s1.metric("Longest Streak", f"{streaks['longest_streak_days']} days")
    s2.metric("Active Days", f"{streaks['active_days']} days")
    s3.metric(
        "Biggest Day",
        f"{streaks['peak_hours']:.1f} hrs",
        f"{streaks['peak_date']}" if streaks["peak_date"] else None,
    )

st.divider()

# --- 7. Multi-Year Evolution ---
st.header("7. Multi-Year Evolution (All-Time)")
trends = get_multi_year_trends(df)
fig_trends = px.line(
    trends,
    x="year",
    y="hours",
    markers=True,
    hover_data=["streams", "skip_rate_pct", "top_artist"],
    color_discrete_sequence=[SPOTIFY_GREEN],
    labels={"year": "Year", "hours": "Hours Listened"},
    title="Total Listening Hours & #1 Artist by Year",
)
fig_trends.update_layout(
    template="plotly_dark",
    paper_bgcolor=SPOTIFY_DARK,
    plot_bgcolor=SPOTIFY_DARK,
    xaxis=dict(dtick=1),
)
st.plotly_chart(fig_trends, use_container_width=True)
st.dataframe(
    trends.rename(
        columns={
            "year": "Year",
            "streams": "Streams",
            "hours": "Hours",
            "skip_rate_pct": "Skip %",
            "top_artist": "#1 Artist",
        }
    ),
    hide_index=True,
    use_container_width=True,
    column_config={
        "Hours": st.column_config.NumberColumn(format="%.1f"),
        "Skip %": st.column_config.NumberColumn(format="%.1f%%"),
    },
)

st.divider()

# --- 8. Extra Explorers (Tabs) ---
tab_story, tab_artist, tab_playback, tab_share = st.tabs(
    ["🎬 Story Mode", "🔍 Artist Deep-Dive", "📱 Playback & Devices", "📤 Shareable Wrapped Card"]
)

with tab_story:
    st.subheader(f"Your {selected_year} Wrapped Story")
    top_artist_name = artist_cmp["current_top_artist"] or "N/A"
    top_song_row = top_songs.iloc[0] if not top_songs.empty else None
    top_song_text = f"{top_song_row['track_name']} by {top_song_row['artist_name']} ({int(top_song_row['streams'])} plays)" if top_song_row is not None else "N/A"
    top_album_name = top_albums.iloc[0]["album_name"] if not top_albums.empty else "N/A"
    peak_hour = int(hourly.sort_values("streams", ascending=False).iloc[0]["hour"]) if not hourly.empty else 0

    slides = [
        ("⏱️ Total Listening", f"You streamed **{kpis['total_hours']:,.1f} hours** ({kpis['total_streams']:,} plays) across **{kpis['unique_artists']:,} artists** in {selected_year}."),
        ("👑 Your #1 Artist", f"**{top_artist_name}** was your most-listened artist of {selected_year}."),
        ("🎵 Your #1 Song", f"You couldn't stop playing **{top_song_text}**."),
        ("💿 Top Album & Peak Hour", f"Your top album was **{top_album_name}**, and your peak listening hour was **{peak_hour:02d}:00 ({selected_tz})**."),
        ("🎭 Your Persona", f"You are **{personality.get('persona', 'Music Lover')}** — {personality.get('description', '')}"),
    ]

    if "story_idx" not in st.session_state:
        st.session_state.story_idx = 0

    idx = st.session_state.story_idx % len(slides)
    title, body = slides[idx]
    st.markdown(
        f"""
        <div style="background: linear-gradient(135deg, #1DB954 0%, #191414 80%); padding: 36px; border-radius: 16px; color: white; margin-bottom: 16px;">
            <h2 style="margin-top:0;">{title}</h2>
            <p style="font-size: 20px; margin-bottom:0;">{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    b_prev, b_pos, b_next = st.columns([1, 2, 1])
    if b_prev.button("⬅️ Previous", use_container_width=True):
        st.session_state.story_idx = (idx - 1) % len(slides)
        st.rerun()
    b_pos.markdown(f"<p style='text-align:center; padding-top:8px;'>Slide {idx + 1} of {len(slides)}</p>", unsafe_allow_html=True)
    if b_next.button("Next ➡️", use_container_width=True):
        st.session_state.story_idx = (idx + 1) % len(slides)
        st.rerun()

with tab_artist:
    st.subheader("All-Time Artist Explorer")
    all_artists = (
        df.groupby("artist_name")["hours_played"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    chosen_artist = st.selectbox("Pick an Artist", all_artists, index=0)
    deep = get_artist_deep_dive(df, chosen_artist)
    if deep:
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("First Heard", deep["first_heard"])
        a2.metric("All-Time Hours", f"{deep['total_hours']:.1f} hrs")
        a3.metric("All-Time Streams", f"{deep['total_streams']:,}")
        a4.metric("Peak Year", str(deep["peak_year"]))

        fig_a_yr = px.bar(
            deep["yearly"],
            x="year",
            y="hours",
            color_discrete_sequence=[SPOTIFY_GREEN],
            labels={"year": "Year", "hours": "Hours Played"},
            title=f"{chosen_artist} — Listening Hours by Year",
        )
        fig_a_yr.update_layout(
            template="plotly_dark",
            paper_bgcolor=SPOTIFY_DARK,
            plot_bgcolor=SPOTIFY_DARK,
            xaxis=dict(dtick=1),
        )
        st.plotly_chart(fig_a_yr, use_container_width=True)
        st.dataframe(
            deep["top_tracks"].rename(
                columns={
                    "track_name": "Track",
                    "streams": "Plays",
                    "minutes": "Minutes",
                    "skips": "Skips",
                    "skip_rate_pct": "Skip %",
                }
            ),
            hide_index=True,
            use_container_width=True,
            column_config={
                "Minutes": st.column_config.NumberColumn(format="%.1f"),
                "Skip %": st.column_config.NumberColumn(format="%.1f%%"),
            },
        )

with tab_playback:
    st.subheader(f"Devices & Playback Behavior ({selected_year})")
    pb = get_playback_behavior(df, selected_year)
    p_col1, p_col2, p_col3 = st.columns(3)
    with p_col1:
        fig_plat = px.pie(
            pb["platforms"],
            names="platform",
            values="streams",
            hole=0.5,
            title="Platforms Used",
        )
        fig_plat.update_layout(template="plotly_dark", paper_bgcolor=SPOTIFY_DARK)
        st.plotly_chart(fig_plat, use_container_width=True)
    with p_col2:
        fig_start = px.bar(
            pb["reason_start"],
            x="streams",
            y="reason_start",
            orientation="h",
            color_discrete_sequence=[SPOTIFY_GREEN],
            title="How Tracks Started",
        )
        fig_start.update_layout(template="plotly_dark", paper_bgcolor=SPOTIFY_DARK, plot_bgcolor=SPOTIFY_DARK, yaxis_title="")
        st.plotly_chart(fig_start, use_container_width=True)
    with p_col3:
        fig_end = px.bar(
            pb["reason_end"],
            x="streams",
            y="reason_end",
            orientation="h",
            color_discrete_sequence=[ACCENT_PURPLE],
            title="How Tracks Ended",
        )
        fig_end.update_layout(template="plotly_dark", paper_bgcolor=SPOTIFY_DARK, plot_bgcolor=SPOTIFY_DARK, yaxis_title="")
        st.plotly_chart(fig_end, use_container_width=True)

with tab_share:
    st.subheader(f"Your {selected_year} Shareable Wrapped Card")
    top_artist_name = artist_cmp["current_top_artist"] or "N/A"
    top_song_name = top_songs.iloc[0]["track_name"] if not top_songs.empty else "N/A"
    top_album_name = top_albums.iloc[0]["album_name"] if not top_albums.empty else "N/A"
    persona_name = personality.get("persona", "Music Lover")

    card_html = f"""
    <div style="background: linear-gradient(135deg, #1DB954 0%, #191414 70%); padding: 28px; border-radius: 16px; color: white; font-family: sans-serif; max-width: 520px;">
        <h2 style="margin-top:0;">🎧 {selected_year} Spotify Wrapped</h2>
        <p><strong>Total Listening:</strong> {kpis['total_hours']:,.1f} hours ({kpis['total_streams']:,} streams)</p>
        <p><strong>#1 Artist:</strong> {top_artist_name}</p>
        <p><strong>#1 Song:</strong> {top_song_name}</p>
        <p><strong>#1 Album:</strong> {top_album_name}</p>
        <p><strong>Personality:</strong> {persona_name}</p>
        <p><strong>Longest Streak:</strong> {streaks['longest_streak_days']} days</p>
        <p style="font-size: 12px; opacity: 0.8; margin-bottom:0;">Maven Music Challenge • Timezone: {selected_tz}</p>
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)
    st.download_button(
        label="⬇️ Download Wrapped Card (HTML)",
        data=card_html,
        file_name=f"spotify_wrapped_{selected_year}.html",
        mime="text/html",
    )

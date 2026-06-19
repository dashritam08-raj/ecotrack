import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from datetime import datetime, timedelta
import random

# ------------------------------
# 1. DATABASE SETUP (SQLite)
# ------------------------------
def init_db():
    conn = sqlite3.connect('ecotrack.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS activities
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  type TEXT,
                  value REAL,
                  co2 REAL,
                  date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS challenges
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  title TEXT,
                  description TEXT,
                  icon TEXT,
                  co2_save REAL,
                  completed INTEGER DEFAULT 0)''')
    # Insert default challenges if empty
    c.execute("SELECT COUNT(*) FROM challenges")
    if c.fetchone()[0] == 0:
        default_challenges = [
            ("Walk More", "Replace 5 car trips with walking or biking.", "🚶", 2.5),
            ("Meatless Monday", "Skip meat for one day this week.", "🌱", 3.0),
            ("Energy Saver", "Reduce electricity usage by 10% this week.", "💡", 1.8),
            ("Waste Warrior", "Reduce waste by recycling more.", "♻️", 1.2),
            ("Plant a Tree", "Support planting a tree in your community.", "🌳", 5.0),
            ("Flight Free", "Avoid air travel this month.", "✈️🚫", 8.0),
        ]
        c.executemany("INSERT INTO challenges (title, description, icon, co2_save) VALUES (?,?,?,?)",
                      default_challenges)
    conn.commit()
    conn.close()

# Helper functions
def get_activities():
    conn = sqlite3.connect('ecotrack.db')
    df = pd.read_sql_query("SELECT * FROM activities ORDER BY date DESC", conn)
    conn.close()
    return df

def add_activity(type_, value, co2, date):
    conn = sqlite3.connect('ecotrack.db')
    c = conn.cursor()
    c.execute("INSERT INTO activities (type, value, co2, date) VALUES (?,?,?,?)",
              (type_, value, co2, date))
    conn.commit()
    conn.close()

def get_challenges():
    conn = sqlite3.connect('ecotrack.db')
    df = pd.read_sql_query("SELECT * FROM challenges", conn)
    conn.close()
    return df

def toggle_challenge(challenge_id):
    conn = sqlite3.connect('ecotrack.db')
    c = conn.cursor()
    c.execute("UPDATE challenges SET completed = 1 - completed WHERE id = ?", (challenge_id,))
    conn.commit()
    conn.close()

def get_score():
    df = get_activities()
    # 5 points per activity + 10 per completed challenge
    activity_points = len(df) * 5
    ch_df = get_challenges()
    challenge_points = ch_df[ch_df['completed'] == 1].shape[0] * 10
    return activity_points + challenge_points

# ------------------------------
# 2. EMISSION FACTORS
# ------------------------------
EMISSION_FACTORS = {
    'car': 0.12, 'bus': 0.05, 'train': 0.03, 'flight': 0.25,
    'bike': 0.0, 'electricity': 0.5, 'gas': 0.2,
    'beef': 3.5, 'chicken': 1.5, 'vegetarian': 0.8, 'vegan': 0.5,
    'waste': 0.5
}
ACTIVITY_NAMES = {
    'car': 'Car (km)', 'bus': 'Bus (km)', 'train': 'Train (km)',
    'flight': 'Flight (km)', 'bike': 'Bicycle / Walk (km)',
    'electricity': 'Electricity (kWh)', 'gas': 'Natural Gas (kWh)',
    'beef': 'Beef (meal)', 'chicken': 'Chicken (meal)',
    'vegetarian': 'Vegetarian (meal)', 'vegan': 'Vegan (meal)',
    'waste': 'Waste (kg)'
}

def get_unit(type_):
    units = {'car':'km','bus':'km','train':'km','flight':'km','bike':'km',
             'electricity':'kWh','gas':'kWh','beef':'meal','chicken':'meal',
             'vegetarian':'meal','vegan':'meal','waste':'kg'}
    return units.get(type_, '')

# ------------------------------
# 3. AI INSIGHTS (Rule-based + optional OpenAI)
# ------------------------------
def generate_insights(df):
    if df.empty:
        return ["Start logging activities to receive personalised insights!"]
    
    # Top category by total CO2
    cat_totals = df.groupby('type')['co2'].sum().sort_values(ascending=False)
    insights = []
    if not cat_totals.empty:
        top = cat_totals.index[0]
        top_val = cat_totals.iloc[0]
        name = ACTIVITY_NAMES.get(top, top)
        if top_val > 1:
            insights.append(f"Your biggest contributor is **{name}** ({top_val:.1f} kg CO₂). "
                            f"Try reducing it by 20% to save {(top_val*0.2):.1f} kg.")
    # Car specific
    if 'car' in cat_totals and cat_totals['car'] > 2:
        insights.append("🚲 You drive a lot – consider swapping short trips for walking or biking.")
    # Meat
    meat = cat_totals.get('beef',0) + cat_totals.get('chicken',0)
    if meat > 3:
        insights.append("🌿 Your meat consumption is high. Try a vegetarian or vegan meal once a week.")
    # Electricity
    if cat_totals.get('electricity',0) > 5:
        insights.append("💡 High electricity usage – unplug devices and switch to LED bulbs.")
    # Flight
    if cat_totals.get('flight',0) > 10:
        insights.append("✈️ Frequent flying? Consider train or video calls to reduce emissions.")
    if not insights:
        insights.append("🌟 You're doing great! Keep up the low-carbon habits.")
    return insights

# ------------------------------
# 4. STREAMLIT UI
# ------------------------------
def main():
    st.set_page_config(page_title="EcoTrack AI", layout="wide")
    st.title("🌱 EcoTrack – Carbon Footprint Awareness")

    # Initialize DB
    init_db()

    # ---- SIDEBAR ----
    st.sidebar.header("Log Your Activity")
    with st.sidebar.form("log_form"):
        type_ = st.selectbox("Activity", list(ACTIVITY_NAMES.keys()), format_func=lambda x: ACTIVITY_NAMES[x])
        value = st.number_input("Quantity", min_value=0.1, step=0.1)
        date = st.date_input("Date", datetime.today())
        submitted = st.form_submit_button("Log Activity")
        if submitted and value > 0:
            co2 = EMISSION_FACTORS[type_] * value
            add_activity(type_, value, co2, date.strftime("%Y-%m-%d"))
            st.success(f"Logged {value} {get_unit(type_)} – {co2:.2f} kg CO₂")
            st.rerun()

    # ---- MAIN DASHBOARD ----
    df = get_activities()
    total_co2 = df['co2'].sum() if not df.empty else 0
    daily_avg = total_co2 / (df['date'].nunique() or 1)
    trees = total_co2 / 20  # 1 tree absorbs ~20kg/year
    score = get_score()

    # Stats row
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total CO₂ (kg)", f"{total_co2:.1f}")
    col2.metric("Daily Avg (kg)", f"{daily_avg:.1f}")
    col3.metric("Actions Logged", len(df))
    col4.metric("Trees Offset", f"{trees:.1f}")
    col5.metric("🏆 Score", score)

    # Charts
    if not df.empty:
        # Weekly trend
        df['date'] = pd.to_datetime(df['date'])
        df_week = df.groupby(df['date'].dt.date)['co2'].sum().reset_index()
        df_week.columns = ['date', 'co2']
        fig1 = px.bar(df_week, x='date', y='co2', title="Weekly CO₂ Trend", labels={'co2':'kg CO₂'})
        st.plotly_chart(fig1, use_container_width=True)

        # Category pie
        cat_totals = df.groupby('type')['co2'].sum().reset_index()
        cat_totals['type'] = cat_totals['type'].map(ACTIVITY_NAMES)
        fig2 = px.pie(cat_totals, values='co2', names='type', title="Emissions by Category")
        st.plotly_chart(fig2, use_container_width=True)

        # Recent activity
        st.subheader("Recent Activity")
        st.dataframe(df.head(10)[['date','type','value','co2']].style.format({'co2':'{:.2f}'}))
    else:
        st.info("No activities yet. Use the sidebar to log your first one!")

    # ---- INSIGHTS ----
    st.subheader("💡 Personalised Insights")
    insights = generate_insights(df)
    for ins in insights:
        st.write(f"- {ins}")

    # ---- CHALLENGES ----
    st.subheader("🏅 Eco Challenges")
    ch_df = get_challenges()
    for _, row in ch_df.iterrows():
        col1, col2, col3 = st.columns([1, 4, 1])
        with col1:
            st.write(row['icon'])
        with col2:
            st.write(f"**{row['title']}** – {row['description']}  \n*Saves {row['co2_save']} kg CO₂*")
        with col3:
            if row['completed']:
                if st.button("✅ Done", key=f"done_{row['id']}"):
                    toggle_challenge(row['id'])
                    st.rerun()
            else:
                if st.button("🚀 Start", key=f"start_{row['id']}"):
                    toggle_challenge(row['id'])
                    st.rerun()

if __name__ == "__main__":
    main()
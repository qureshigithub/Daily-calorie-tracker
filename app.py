"""
Calorie Tracker (Pakistani meals) - Streamlit + Groq
Run locally:  streamlit run app.py
"""
import json
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Calorie Tracker", page_icon="🍽️", layout="centered")

# ----------------------------------------------------------------- settings
DATA_FILE = "calorie_data.json"
TZ = ZoneInfo("Asia/Karachi")
DEFAULT_MODEL = "openai/gpt-oss-20b"  # free Groq model; can be changed in secrets

ACTIVITY = {
    "Sedentary (little or no exercise)": 1.2,
    "Light (exercise 1-3 days/week)": 1.375,
    "Moderate (exercise 3-5 days/week)": 1.55,
    "Active (exercise 6-7 days/week)": 1.725,
    "Very active (hard daily exercise or physical job)": 1.9,
}
GOALS = {
    "Maintain weight": 0,
    "Gradual loss (about 0.5 kg/week)": -500,
    "Gradual gain (about 0.25 kg/week)": 250,
}
SAFE_MIN = {"Female": 1200, "Male": 1500}          # never go below this
MACRO_SPLIT = {"protein": 0.20, "carbs": 0.50, "fat": 0.30}
KCAL_PER_GRAM = {"protein": 4, "carbs": 4, "fat": 9}
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]

# ------------------------------------------------------------ food database
# (name, portion, grams, kcal, protein g, carbs g, fat g)  - average home recipes
FOOD_KEYS = ("name", "portion", "grams", "kcal", "protein", "carbs", "fat")
FOODS = [
    ("Roti / Chapati (whole wheat)", "1 medium", 40, 120, 4, 24, 1),
    ("Paratha (plain)", "1 medium", 80, 260, 5, 36, 11),
    ("Aloo paratha", "1 medium", 120, 330, 7, 45, 14),
    ("Naan (plain)", "1 piece", 90, 260, 8, 45, 5),
    ("Puri", "1 piece", 25, 100, 2, 11, 5.5),
    ("Bread (white)", "1 slice", 28, 75, 2.5, 14, 1),
    ("Rusk", "2 pieces", 30, 125, 3, 22, 3),
    ("Plain biscuits", "4 pieces", 25, 115, 2, 19, 3.5),
    ("Chawal (plain boiled rice)", "1 cup cooked", 160, 205, 4, 45, 0.5),
    ("Chicken biryani", "1 plate", 300, 500, 22, 60, 18),
    ("Chicken pulao", "1 plate", 300, 450, 20, 60, 14),
    ("Daal (masoor / moong)", "1 cup", 200, 230, 12, 30, 7),
    ("Daal chana", "1 cup", 200, 280, 14, 38, 8),
    ("Chana masala (cholay)", "1 cup", 200, 290, 12, 38, 10),
    ("Rajma", "1 cup", 200, 260, 13, 35, 7),
    ("Chicken salan", "1 cup", 200, 300, 26, 8, 18),
    ("Chicken karahi", "1 cup", 200, 380, 28, 6, 27),
    ("Beef / mutton qorma", "1 cup", 200, 420, 26, 8, 31),
    ("Aloo gosht", "1 cup", 220, 360, 20, 18, 23),
    ("Nihari", "1 cup", 220, 450, 28, 10, 33),
    ("Haleem", "1 cup", 220, 330, 20, 30, 14),
    ("Aloo ki sabzi", "1 cup", 180, 220, 3, 28, 11),
    ("Mix sabzi", "1 cup", 180, 180, 4, 16, 11),
    ("Bhindi", "1 cup", 150, 170, 3, 12, 12),
    ("Palak / saag", "1 cup", 200, 180, 6, 10, 13),
    ("Fried fish", "1 piece", 120, 280, 22, 8, 18),
    ("Chicken tikka", "1 leg piece", 150, 250, 30, 3, 13),
    ("Seekh kabab", "2 pieces", 100, 260, 17, 3, 20),
    ("Shami kabab", "1 piece", 50, 130, 8, 6, 8),
    ("Chapli kabab", "1 piece", 100, 300, 17, 6, 23),
    ("Anda (boiled egg)", "1 large", 50, 75, 6, 0.6, 5),
    ("Fried egg / omelette", "1 egg", 60, 120, 6.5, 1, 10),
    ("Dahi (plain yogurt)", "1 cup", 245, 150, 8.5, 11.5, 8),
    ("Raita", "1/2 cup", 120, 70, 3, 6, 3.5),
    ("Lassi (sweet)", "1 glass", 250, 220, 7, 35, 6),
    ("Lassi (salted)", "1 glass", 250, 120, 7, 10, 6),
    ("Chai with milk and sugar", "1 cup", 150, 90, 2.5, 13, 3),
    ("Chai with milk, no sugar", "1 cup", 150, 50, 2.5, 4, 3),
    ("Doodh patti", "1 cup", 200, 150, 5, 17, 7),
    ("Milk (full cream)", "1 glass", 250, 160, 8, 12, 9),
    ("Samosa (aloo)", "1 piece", 60, 160, 3, 17, 9),
    ("Pakora", "4 pieces", 60, 180, 4, 14, 12),
    ("Chana chaat", "1 cup", 180, 220, 10, 34, 5),
    ("Fruit chaat", "1 cup", 180, 130, 1.5, 32, 0.5),
    ("Kachumber salad", "1 cup", 150, 30, 1, 6, 0.3),
    ("Banana", "1 medium", 118, 105, 1.3, 27, 0.4),
    ("Apple", "1 medium", 180, 95, 0.5, 25, 0.3),
    ("Mango", "1 cup sliced", 165, 99, 1.4, 25, 0.6),
    ("Kinnow / orange", "1 medium", 130, 60, 1.2, 15, 0.2),
    ("Khajoor (dates)", "3 pieces", 24, 70, 0.6, 18, 0.1),
    ("Badam (almonds)", "10 pieces", 12, 70, 2.5, 2.5, 6),
    ("Kheer", "1/2 cup", 120, 190, 5, 28, 6),
    ("Suji halwa", "1/2 cup", 100, 330, 4, 42, 16),
    ("Gulab jamun", "1 piece", 40, 150, 2, 22, 6),
    ("Jalebi", "2 pieces", 50, 190, 1, 30, 7.5),
    ("Desi ghee", "1 tbsp", 13, 115, 0, 0, 13),
    ("Cooking oil", "1 tbsp", 14, 124, 0, 0, 14),
    ("Sugar", "1 tsp", 4, 16, 0, 4, 0),
]


# ------------------------------------------------------------ data helpers
def today():
    return datetime.now(TZ).date()


def empty_data():
    return {"profile": None, "custom_foods": [], "log": {}, "settings": {"dark": False}}


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                base = empty_data()
                base.update(json.load(f))
                return base
        except (json.JSONDecodeError, OSError):
            st.warning("Saved data could not be read. Starting with a fresh log.")
    return empty_data()


def save_data(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)  # safe write: file is never half-written


def all_foods(data):
    foods = {f[0]: dict(zip(FOOD_KEYS, f)) for f in FOODS}
    for c in data["custom_foods"]:
        foods[c["name"]] = c
    return foods


def day_totals(data, day_key):
    t = {"kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0}
    for e in data["log"].get(day_key, []):
        for k in t:
            t[k] += e[k] * e["servings"]
    return t


# --------------------------------------------------------- calculation logic
def eligibility_message(p):
    """Return a message if targets must NOT be shown, else None."""
    if p["age"] < 18:
        return ("Daily targets are not shown for people under 18, because growing bodies "
                "have different needs. A registered dietitian or doctor can guide you. "
                "You can still log food.")
    if p["sex"] == "Female" and p.get("pregnant_or_bf"):
        return ("Daily targets are not shown during pregnancy or breastfeeding, because needs "
                "change week to week. Please ask a registered dietitian or your doctor. "
                "You can still log food.")
    return None


def calc_targets(p):
    w, h, a = p["weight"], p["height_cm"], p["age"]
    sex_const = 5 if p["sex"] == "Male" else -161
    bmr = 10 * w + 6.25 * h - 5 * a + sex_const
    factor = ACTIVITY[p["activity"]]
    tdee = bmr * factor
    adjust = GOALS[p["goal"]]
    bmi = w / (h / 100) ** 2
    note = ""
    if adjust < 0 and bmi < 18.5:
        adjust = 0
        note = ("Your BMI is below 18.5, so a weight-loss target is not set. "
                "Your target is set to maintain. A dietitian can help with goals.")
    safe_min = max(SAFE_MIN[p["sex"]], bmr)
    raw = tdee + adjust
    target = round(max(raw, safe_min) / 10) * 10
    if raw < safe_min:
        note = f"Target raised to the safe minimum of {safe_min:.0f} kcal."
    macros = {m: target * MACRO_SPLIT[m] / KCAL_PER_GRAM[m] for m in MACRO_SPLIT}
    return {"bmr": bmr, "factor": factor, "tdee": tdee, "adjust": adjust, "bmi": bmi,
            "safe_min": safe_min, "raw": raw, "target": target, "macros": macros,
            "sex_const": sex_const, "note": note}


def show_calculation(p, t):
    sign = "+ 5" if p["sex"] == "Male" else "− 161"
    st.markdown(f"""
**Step 1 · BMR (Mifflin-St Jeor)**
10 × {p['weight']:g} kg + 6.25 × {p['height_cm']:.1f} cm − 5 × {p['age']} yrs {sign} = **{t['bmr']:.0f} kcal**

**Step 2 · Activity**
{t['bmr']:.0f} × {t['factor']} = **{t['tdee']:.0f} kcal** (calories to maintain weight)

**Step 3 · Goal**
{t['tdee']:.0f} {t['adjust']:+d} = {t['raw']:.0f} kcal

**Step 4 · Safety check**
Safe minimum = the higher of {SAFE_MIN[p['sex']]} kcal and your BMR = {t['safe_min']:.0f} kcal

**Daily target: {t['target']} kcal** (rounded to nearest 10)

**Macros:** protein 20% = {t['macros']['protein']:.0f} g · carbs 50% = {t['macros']['carbs']:.0f} g · fat 30% = {t['macros']['fat']:.0f} g
(protein and carbs 4 kcal/g, fat 9 kcal/g)
""")
    if t["note"]:
        st.info(t["note"])


# --------------------------------------------------------------- Groq (AI)
def get_secret(name, default=None):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name, default)


SYSTEM_PROMPT = (
    "You are a friendly helper for Pakistani home food. Suggest meals using ONLY foods "
    "from the list given, in the household portions given. Never use shaming or guilt "
    "language and never call foods good or bad. Never suggest skipping meals, fasting, or "
    "eating less than the user's remaining calories allow for a balanced day. No medical "
    "advice; for health conditions suggest a registered dietitian. Give 3 short ideas, "
    "each with approximate kcal and protein, using the numbers from the list."
)


def ask_groq(user_prompt):
    key = get_secret("GROQ_API_KEY")
    if not key:
        return "AI is not set up yet. Add GROQ_API_KEY in Streamlit secrets."
    model = get_secret("GROQ_MODEL", DEFAULT_MODEL)
    extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}
    try:
        resp = Groq(api_key=key).chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": user_prompt}],
            temperature=0.5,
            max_tokens=1200,
            **extra,
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"AI request failed: {e}"


# ------------------------------------------------------------------ theme
def apply_theme(dark):
    if dark:
        bg, card, text, border, accent = "#15191c", "#1f2529", "#eef1f2", "#3a4247", "#4fb38a"
    else:
        bg, card, text, border, accent = "#ffffff", "#f3f6f5", "#1b1f22", "#d6dcda", "#1f7a56"
    st.markdown(f"""
<style>
.stApp, [data-testid="stHeader"] {{ background: {bg}; color: {text}; }}
[data-testid="stSidebar"] {{ background: {card}; }}
.stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3,
.stApp summary, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {{ color: {text} !important; }}
.stApp input, .stApp textarea, [data-baseweb="select"] > div {{
    background: {card} !important; color: {text} !important; border-color: {border} !important; }}
[data-baseweb="popover"] ul, [data-baseweb="popover"] li {{ background: {card}; color: {text}; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
    min-height: 3rem; font-size: 1.05rem; border-radius: 10px; width: 100%;
    background: {card}; color: {text}; border: 1px solid {border}; }}
.stButton > button:hover, .stFormSubmitButton > button:hover {{ border-color: {accent}; color: {accent}; }}
[data-testid="stMetric"] {{ background: {card}; border: 1px solid {border};
    border-radius: 10px; padding: 12px 14px; }}
[data-testid="stExpander"] details {{ background: {card}; border-color: {border}; }}
.stProgress > div > div > div > div {{ background: {accent}; }}
</style>""", unsafe_allow_html=True)


# =================================================================== APP
data = load_data()

with st.sidebar:
    st.header("🍽️ Calorie Tracker")
    dark = st.toggle("🌙 Dark mode", value=data["settings"].get("dark", False))
    if dark != data["settings"].get("dark", False):
        data["settings"]["dark"] = dark
        save_data(data)
    st.caption("Food values are averages for home recipes. Oil and portion size can change "
               "them. This app is for general tracking, not medical advice.")
apply_theme(dark)

profile = data["profile"]
block_msg = eligibility_message(profile) if profile else None
targets = calc_targets(profile) if profile and not block_msg else None
today_key = str(today())

tab_dash, tab_log, tab_custom, tab_profile, tab_ai = st.tabs(
    ["📊 Dashboard", "🍛 Food log", "➕ My foods", "👤 Profile", "✨ Meal ideas"])

# ------------------------------------------------------------ dashboard
with tab_dash:
    st.subheader(f"Today, {today().strftime('%d %b %Y')}")
    totals = day_totals(data, today_key)
    if not profile:
        st.info("Start by filling in the Profile tab to get your daily target.")
    elif block_msg:
        st.info(block_msg)

    c1, c2, c3 = st.columns(3)
    c1.metric("Eaten", f"{totals['kcal']:.0f} kcal")
    if targets:
        remaining = targets["target"] - totals["kcal"]
        c2.metric("Target", f"{targets['target']} kcal")
        c3.metric("Remaining" if remaining >= 0 else "Above target", f"{abs(remaining):.0f} kcal")
        st.progress(min(totals["kcal"] / targets["target"], 1.0))
        if remaining < 0:
            st.caption("Some days are higher than others, and that's okay. "
                       "Your weekly pattern matters more than one day.")

    st.markdown("#### Macros today")
    m1, m2, m3 = st.columns(3)
    for col, m in zip((m1, m2, m3), ("protein", "carbs", "fat")):
        goal = f" / {targets['macros'][m]:.0f} g" if targets else ""
        col.metric(m.capitalize(), f"{totals[m]:.0f} g{goal}")

    st.markdown("#### Last 7 days")
    days = [today() - timedelta(days=i) for i in range(6, -1, -1)]
    trend = pd.DataFrame({"Eaten (kcal)": [day_totals(data, str(d))["kcal"] for d in days]},
                         index=pd.to_datetime(days))
    if targets:
        trend["Target (kcal)"] = targets["target"]
    st.line_chart(trend)

# ------------------------------------------------------------- food log
with tab_log:
    foods = all_foods(data)
    log_day = st.date_input("Date", value=today(), max_value=today())
    day_key = str(log_day)

    meal = st.selectbox("Meal", MEALS)
    choice = st.selectbox(
        "Food (type to search)", sorted(foods),
        format_func=lambda n: f"{n} · {foods[n]['portion']} ({foods[n]['grams']:g} g, {foods[n]['kcal']:g} kcal)")
    servings = st.number_input("How many portions?", 0.25, 10.0, 1.0, step=0.25)
    f = foods[choice]
    st.caption(f"Adds {f['kcal'] * servings:.0f} kcal · protein {f['protein'] * servings:.1f} g · "
               f"carbs {f['carbs'] * servings:.1f} g · fat {f['fat'] * servings:.1f} g")
    if st.button("➕ Add to log"):
        entry = {"id": uuid.uuid4().hex, "meal": meal, "servings": servings,
                 **{k: f[k] for k in FOOD_KEYS}}
        data["log"].setdefault(day_key, []).append(entry)
        save_data(data)
        st.rerun()

    st.divider()
    entries = data["log"].get(day_key, [])
    st.markdown(f"#### {log_day.strftime('%d %b')} · {day_totals(data, day_key)['kcal']:.0f} kcal")
    for m in MEALS:
        items = [e for e in entries if e["meal"] == m]
        subtotal = sum(e["kcal"] * e["servings"] for e in items)
        with st.expander(f"{m} · {subtotal:.0f} kcal", expanded=bool(items)):
            if not items:
                st.caption("Nothing logged yet. Add a food above.")
            for e in items:
                st.write(f"**{e['name']}** · {e['portion']} × {e['servings']:g} "
                         f"= {e['kcal'] * e['servings']:.0f} kcal")
                a, b, c, d = st.columns([1.2, 1.3, 1, 1])
                new_s = a.number_input("Portions", 0.25, 10.0, float(e["servings"]), 0.25,
                                       key=f"s_{e['id']}")
                new_m = b.selectbox("Meal", MEALS, index=MEALS.index(e["meal"]), key=f"m_{e['id']}")
                c.write("")
                if c.button("💾 Save", key=f"u_{e['id']}"):
                    e["servings"], e["meal"] = new_s, new_m
                    save_data(data)
                    st.rerun()
                d.write("")
                if d.button("🗑️ Delete", key=f"d_{e['id']}"):
                    data["log"][day_key] = [x for x in entries if x["id"] != e["id"]]
                    save_data(data)
                    st.rerun()

# ---------------------------------------------------------- custom foods
with tab_custom:
    st.subheader("Add your own food")
    with st.form("custom_food", clear_on_submit=True):
        name = st.text_input("Food name", placeholder="e.g. Ammi's daal mash")
        portion = st.text_input("Portion", placeholder="e.g. 1 cup")
        c1, c2 = st.columns(2)
        grams = c1.number_input("Grams per portion", 1.0, 2000.0, 100.0)
        kcal = c2.number_input("Calories per portion", 0.0, 3000.0, 100.0)
        c3, c4, c5 = st.columns(3)
        prot = c3.number_input("Protein g", 0.0, 300.0, 0.0)
        carb = c4.number_input("Carbs g", 0.0, 300.0, 0.0)
        fat = c5.number_input("Fat g", 0.0, 300.0, 0.0)
        if st.form_submit_button("➕ Save food"):
            name = name.strip()
            if not name or not portion.strip():
                st.error("Please enter a food name and a portion.")
            elif name in all_foods(data):
                st.error("A food with this name already exists. Try a different name.")
            else:
                data["custom_foods"].append({"name": name, "portion": portion.strip(),
                                             "grams": grams, "kcal": kcal, "protein": prot,
                                             "carbs": carb, "fat": fat})
                save_data(data)
                st.success(f"Saved {name}. It now appears in the food log.")
                est = 4 * prot + 4 * carb + 9 * fat
                if kcal > 0 and est > 0 and abs(est - kcal) / kcal > 0.2:
                    st.warning(f"Check: macros add up to about {est:.0f} kcal, "
                               f"but calories were entered as {kcal:.0f}.")

    st.markdown("#### My foods")
    if not data["custom_foods"]:
        st.caption("No custom foods yet.")
    for i, cf in enumerate(data["custom_foods"]):
        a, b = st.columns([4, 1])
        a.write(f"**{cf['name']}** · {cf['portion']} ({cf['grams']:g} g) · {cf['kcal']:g} kcal · "
                f"P {cf['protein']:g} · C {cf['carbs']:g} · F {cf['fat']:g}")
        if b.button("🗑️", key=f"cf_{i}"):
            data["custom_foods"].pop(i)
            save_data(data)
            st.rerun()

# --------------------------------------------------------------- profile
with tab_profile:
    st.subheader("Your profile")
    p = profile or {}
    age = st.number_input("Age (years)", 10, 100, int(p.get("age", 30)))
    sex = st.radio("Sex", ["Female", "Male"], horizontal=True,
                   index=["Female", "Male"].index(p.get("sex", "Female")))
    special = False
    if sex == "Female":
        special = st.checkbox("I am pregnant or breastfeeding", value=p.get("pregnant_or_bf", False))

    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True,
                    index=0 if p.get("height_unit", "cm") == "cm" else 1)
    saved_cm = float(p.get("height_cm", 165.0))
    if unit == "cm":
        height_cm = st.number_input("Height (cm)", 120.0, 230.0, saved_cm, step=0.5)
    else:
        total_in = saved_cm / 2.54
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", 4, 7, min(max(int(total_in // 12), 4), 7))
        inch = c2.number_input("Inches", 0.0, 11.5, min(round(total_in % 12 * 2) / 2, 11.5), step=0.5)
        height_cm = ft * 30.48 + inch * 2.54
        st.caption(f"= {height_cm:.1f} cm")

    weight = st.number_input("Weight (kg)", 30.0, 250.0, float(p.get("weight", 65.0)), step=0.5)
    activity = st.selectbox("Activity level", list(ACTIVITY),
                            index=list(ACTIVITY).index(p.get("activity", list(ACTIVITY)[0])))
    goal = st.selectbox("Goal", list(GOALS), index=list(GOALS).index(p.get("goal", list(GOALS)[0])))

    if st.button("💾 Save profile"):
        data["profile"] = {"age": int(age), "sex": sex, "pregnant_or_bf": special,
                           "height_unit": unit, "height_cm": round(height_cm, 1),
                           "weight": weight, "activity": activity, "goal": goal}
        save_data(data)
        st.rerun()

    if profile:
        st.divider()
        st.markdown("#### How your target is calculated")
        if block_msg:
            st.info(block_msg)
        else:
            show_calculation(profile, targets)

    st.divider()
    st.markdown("#### Backup")
    st.caption("Download a backup now and then. You can restore it here anytime.")
    st.download_button("⬇️ Download backup", json.dumps(data, ensure_ascii=False, indent=2),
                       file_name="calorie_backup.json", mime="application/json")
    up = st.file_uploader("Restore from backup", type="json")
    if up and st.button("♻️ Restore backup"):
        try:
            restored = json.load(up)
            if not isinstance(restored, dict) or "log" not in restored:
                raise ValueError
            base = empty_data()
            base.update(restored)
            save_data(base)
            st.rerun()
        except (ValueError, json.JSONDecodeError):
            st.error("This file is not a valid backup from this app.")

# ----------------------------------------------------------- AI ideas
with tab_ai:
    st.subheader("Meal ideas")
    st.caption("Ideas come from an AI model (Groq). Your log and totals always use the "
               "food database numbers, not the AI.")
    if not targets:
        st.info("Meal ideas need a saved profile with a daily target.")
    else:
        t = day_totals(data, today_key)
        rem_kcal = targets["target"] - t["kcal"]
        rem_p = targets["macros"]["protein"] - t["protein"]
        st.write(f"Remaining today: **{max(rem_kcal, 0):.0f} kcal**, protein **{max(rem_p, 0):.0f} g**")
        pref = st.text_input("Any preference? (optional)", placeholder="e.g. vegetarian, light dinner, no rice")
        if st.button("✨ Suggest meals"):
            food_list = "\n".join(f"- {f['name']}: {f['portion']}, {f['kcal']:g} kcal, "
                                  f"protein {f['protein']:g} g" for f in all_foods(data).values())
            prompt = (f"Remaining calories today: {rem_kcal:.0f} kcal. Remaining protein: {rem_p:.0f} g.\n"
                      f"Preference: {pref or 'none'}.\n"
                      "If remaining calories are low or below zero, suggest light, filling options "
                      "or ideas for tomorrow, kindly.\n"
                      f"Food list:\n{food_list}")
            with st.spinner("Thinking of meal ideas..."):
                st.markdown(ask_groq(prompt))

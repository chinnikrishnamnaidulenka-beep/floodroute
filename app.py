import html, io, json, math, sqlite3

import folium
import streamlit as st
from google import genai
from google.genai import types
from PIL import Image, ImageOps
from streamlit_folium import st_folium

MODEL = "gemini-3.6-flash"  # change here if AI Studio shows a different model
LEVELS = {1: ("Ankle deep", "orange"), 2: ("Knee deep", "red"), 3: ("Unsafe", "darkred")}
KARACHI = [24.8607, 67.0011]

st.set_page_config(page_title="FloodRoute", page_icon="🌊", layout="wide")


def db():
    con = sqlite3.connect("reports.db")
    con.execute("""CREATE TABLE IF NOT EXISTS reports(
        id INTEGER PRIMARY KEY, lat REAL, lon REAL, area TEXT, severity INTEGER,
        complaint TEXT, confirms INTEGER DEFAULT 0, cleared INTEGER DEFAULT 0)""")
    return con


def run(sql, args=()):
    con = db()
    with con:
        rows = con.execute(sql, args).fetchall()
    con.close()
    return rows


def analyse(photo, area, language):
    img = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    prompt = (
        "Look at this street photo. Reply in JSON with keys flooded (true/false), "
        "severity (1 ankle deep, 2 knee deep, 3 unsafe) and complaint (a short, polite "
        f"complaint to the water authority in {language}, about the street at: {area}). "
        "Do not invent details that are not visible."
    )
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    res = client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"), prompt],
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(res.text)


def priority(severity, confirms):
    return 3 * severity + 2 * math.log(1 + confirms)


st.title("FloodRoute")
st.write("Know before you wade: flooded streets in Karachi, reported by neighbours.")

rows = run("SELECT id,lat,lon,area,severity,complaint,confirms FROM reports WHERE cleared=0")
rows.sort(key=lambda r: priority(r[4], r[6]), reverse=True)

left, right = st.columns([3, 2])

with left:
    st.subheader("Live map")
    st.caption("Click the map to choose the location of a new report.")
    fmap = folium.Map(location=KARACHI, zoom_start=11)
    for _, lat, lon, area, sev, _, confirms in rows:
        label, colour = LEVELS[sev]
        folium.Marker(
            [lat, lon],
            popup=f"{html.escape(area)}: {label}, {confirms} confirmations",
            icon=folium.Icon(color=colour, icon="tint"),
        ).add_to(fmap)
    clicked = st_folium(fmap, height=500, use_container_width=True,
                        returned_objects=["last_clicked"]).get("last_clicked")

with right:
    st.subheader("Report a flooded street")
    photo = st.file_uploader("Photo", type=["jpg", "jpeg", "png"])
    area = st.text_input("Street or area name")
    language = st.radio("Complaint language", ["English", "Urdu"], horizontal=True)
    if clicked:
        st.write(f"Location: {clicked['lat']:.4f}, {clicked['lng']:.4f}")
    if st.button("Check photo", type="primary"):
        if not (photo and area and clicked):
            st.warning("Add a photo and an area name, then click the map.")
        else:
            try:
                with st.spinner("Checking the photo"):
                    result = analyse(photo, area, language)
                if not result.get("flooded"):
                    st.info("The AI saw no flooding. You can still set the level and save.")
                st.session_state.severity = min(3, max(1, int(result.get("severity") or 1)))
                st.session_state.complaint = str(result.get("complaint") or "")
            except Exception as e:
                st.error(f"AI check failed. Fill in the details yourself. ({e})")

    st.session_state.setdefault("severity", 1)
    st.session_state.setdefault("complaint", "")
    severity = st.selectbox("Water level (estimate, please correct it)", list(LEVELS),
                            format_func=lambda s: LEVELS[s][0], key="severity")
    complaint = st.text_area("Complaint", key="complaint", height=140)
    if st.button("Save report"):
        if not (area and clicked):
            st.warning("Add an area name and click the map first.")
        else:
            run("INSERT INTO reports(lat,lon,area,severity,complaint) VALUES(?,?,?,?,?)",
                (clicked["lat"], clicked["lng"], area, severity, complaint))
            st.rerun()

st.subheader("Open reports, most urgent first")
if not rows:
    st.write("No reports yet. Add the first one above.")
for rid, _, _, area, sev, text, confirms in rows:
    with st.expander(f"{area}: {LEVELS[sev][0]} (priority {priority(sev, confirms):.1f})"):
        st.text(text)
        a, b = st.columns(2)
        if a.button("Still flooded", key=f"s{rid}"):
            run("UPDATE reports SET confirms=confirms+1 WHERE id=?", (rid,))
            st.rerun()
        if b.button("Cleared", key=f"c{rid}"):
            run("UPDATE reports SET cleared=1 WHERE id=?", (rid,))
            st.rerun()

# FloodRoute
Know before you wade: a live map of flooded streets in Karachi. Gemini estimates water level from a photo and drafts a complaint.

## Run
1. `pip install -r requirements.txt`
2. Create `.streamlit/secrets.toml` containing `GEMINI_API_KEY = "your key"`
3. `streamlit run app.py`

## Built with
Python, Streamlit, Folium, OpenStreetMap, SQLite, Google Gemini

## Limits
Water level is an AI estimate. Complaints are drafted, not sent. Reports are stored locally and can reset on redeploy.

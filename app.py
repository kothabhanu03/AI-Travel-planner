import os, json, time
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, session
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import folium
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from io import BytesIO

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
HEADERS = {"User-Agent": "AITravelPlannerHackathon/1.0 (student project)"}
USERS_FILE = os.path.join(app.root_path, "users.json")

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}

def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)

def login_required():
    if "user" not in session:
        flash("Please log in to access your travel planner.")
        return False
    return True

def geocode(place):
    """Find a place with OpenStreetMap Nominatim. Keep requests at least 1 sec apart."""
    time.sleep(1)
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "jsonv2", "limit": 1},
        headers=HEADERS, timeout=20
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        return None
    item = results[0]
    return {"name": item["display_name"], "lat": float(item["lat"]), "lon": float(item["lon"])}

def gemini_itinerary(destination, days, interests, budget):
    if not GEMINI_API_KEY:
        return None
    prompt = f"""Create a practical {days}-day travel itinerary for {destination}.
Interests: {interests}. Total budget in INR: {budget}.
Return ONLY valid JSON with this structure:
{{"days":[{{"day":1,"title":"...","activities":[{{"time":"Morning","place":"...","description":"...","estimated_cost":500}}]}}],"estimated_total":5000,"tips":["..."]}}
Use realistic places and costs in INR. Do not include markdown fences."""
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
    response = requests.post(
        url + "?key=" + GEMINI_API_KEY,
        json={"contents":[{"parts":[{"text":prompt}]}],
              "generationConfig":{"responseMimeType":"application/json"}},
        timeout=45
    )
    response.raise_for_status()
    text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)

def fallback_itinerary(destination, days, interests, budget):
    per_day = max(300, int(budget / max(days, 1) / 3))
    return {
        "days": [
            {"day": d, "title": f"Explore {destination} — Day {d}",
             "activities": [
                 {"time":"Morning", "place":f"Popular attractions in {destination}", "description":"Visit a well-known local attraction.", "estimated_cost":per_day},
                 {"time":"Afternoon", "place":"Local food and culture", "description":f"Explore places related to {interests or 'sightseeing'}.", "estimated_cost":per_day},
                 {"time":"Evening", "place":"Market or scenic area", "description":"Enjoy the local surroundings.", "estimated_cost":per_day}
             ]} for d in range(1, days+1)
        ],
        "estimated_total": per_day * 3 * days,
        "tips":["Check opening hours before visiting.","Keep some money aside for emergencies.","Use trusted transport services."]
    }

def get_weather(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    response = requests.get(url, params={
        "latitude":lat, "longitude":lon,
        "daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone":"auto", "forecast_days":7
    }, timeout=20)
    response.raise_for_status()
    return response.json().get("daily", {})

def build_map(place):
    m = folium.Map(location=[place["lat"], place["lon"]], zoom_start=13)
    folium.Marker([place["lat"], place["lon"]], tooltip=place["name"],
                  popup=place["name"], icon=folium.Icon(color="blue")).add_to(m)
    path = os.path.join(app.root_path, "static", "maps", "trip_map.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    m.save(path)
    return "maps/trip_map.html"

@app.route("/")
def home():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 6:
            flash("Enter your name, a valid email, and a password with at least 6 characters.")
            return render_template("register.html")
        users = load_users()
        if email in users:
            flash("An account with this email already exists. Please log in.")
            return redirect(url_for("login"))
        users[email] = {"username": username, "password": generate_password_hash(password)}
        save_users(users)
        session["user"] = username
        flash("Account created successfully. Welcome!")
        return redirect(url_for("home"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = load_users().get(email)
        if user and check_password_hash(user["password"], password):
            session["user"] = user["username"]
            flash("Logged in successfully.")
            return redirect(url_for("home"))
        flash("Incorrect email or password. Please try again.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("login"))

@app.route("/plan", methods=["POST"])
def plan():
    if not login_required():
        return redirect(url_for("login"))
    destination = request.form.get("destination","").strip()
    interests = request.form.get("interests","Sightseeing").strip()
    try:
        days = int(request.form.get("days", 2))
        budget = float(request.form.get("budget", 5000))
        if not destination or not 1 <= days <= 7 or budget <= 0:
            raise ValueError()
    except ValueError:
        flash("Enter a destination, 1–7 days, and a budget greater than zero.")
        return redirect(url_for("home"))
    try:
        place = geocode(destination)
        if not place:
            flash("Destination not found. Try a city or popular place name.")
            return redirect(url_for("home"))
        itinerary = gemini_itinerary(destination, days, interests, budget)
        ai_used = itinerary is not None
        if itinerary is None:
            itinerary = fallback_itinerary(destination, days, interests, budget)
        map_file = build_map(place)
        trip = {"destination":destination, "days":days, "budget":budget,
                "interests":interests, "place":place, "itinerary":itinerary,
                "ai_used":ai_used, "map_file":map_file}
        session["trip"] = trip
        return render_template("results.html", trip=trip)
    except requests.RequestException as e:
        flash("A map or weather service is temporarily unavailable. Check your internet connection and try again.")
        return redirect(url_for("home"))
    except Exception as e:
        app.logger.exception(e)
        flash("Could not create the trip plan. Please check your inputs and try again.")
        return redirect(url_for("home"))

@app.route("/map")
def map_page():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        flash("Create a trip plan first.")
        return redirect(url_for("home"))
    return render_template("map.html", trip=trip)

@app.route("/weather")
def weather_page():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        flash("Create a trip plan first.")
        return redirect(url_for("home"))
    try:
        weather = get_weather(trip["place"]["lat"], trip["place"]["lon"])
        return render_template("weather.html", trip=trip, weather=weather)
    except requests.RequestException:
        flash("Weather service is unavailable right now.")
        return redirect(url_for("results"))

@app.route("/budget")
def budget_page():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        flash("Create a trip plan first.")
        return redirect(url_for("home"))
    total = float(trip["itinerary"].get("estimated_total", 0))
    return render_template("budget.html", trip=trip, total=total, over=total > float(trip["budget"]))

@app.route("/results")
def results():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        return redirect(url_for("home"))
    return render_template("results.html", trip=trip)

@app.route("/download/markdown")
def download_markdown():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        return redirect(url_for("home"))
    lines = [f"# AI Travel Plan: {trip['destination']}", f"Days: {trip['days']}", f"Budget: ₹{trip['budget']}", ""]
    for day in trip["itinerary"].get("days", []):
        lines += [f"## Day {day.get('day')}: {day.get('title','') }"]
        for a in day.get("activities", []):
            lines.append(f"- **{a.get('time','')} — {a.get('place','')}**: {a.get('description','')} (₹{a.get('estimated_cost',0)})")
        lines.append("")
    lines += [f"Estimated total: ₹{trip['itinerary'].get('estimated_total',0)}", "", "## Tips"]
    lines += ["- " + t for t in trip["itinerary"].get("tips", [])]
    data = "\n".join(lines)
    return app.response_class(data, mimetype="text/markdown",
        headers={"Content-Disposition":"attachment; filename=travel_plan.md"})

@app.route("/download/pdf")
def download_pdf():
    if not login_required():
        return redirect(url_for("login"))
    trip = session.get("trip")
    if not trip:
        return redirect(url_for("home"))
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"AI Travel Plan: {trip['destination']}", styles["Title"]),
             Spacer(1, 12), Paragraph(f"Duration: {trip['days']} days | Budget: Rs. {trip['budget']}", styles["Normal"]),
             Spacer(1, 12)]
    for day in trip["itinerary"].get("days", []):
        story.append(Paragraph(f"Day {day.get('day')}: {day.get('title','')}", styles["Heading2"]))
        for a in day.get("activities", []):
            story.append(Paragraph(f"{a.get('time','')} — {a.get('place','')}: {a.get('description','')} (Rs. {a.get('estimated_cost',0)})", styles["BodyText"]))
            story.append(Spacer(1, 5))
    story.append(Paragraph(f"Estimated total: Rs. {trip['itinerary'].get('estimated_total',0)}", styles["Heading2"]))
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="travel_plan.pdf", mimetype="application/pdf")

if __name__ == "__main__":
    app.run(debug=True)

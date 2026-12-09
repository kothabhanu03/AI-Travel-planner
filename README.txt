AI TRAVEL PLANNER WITH BUDGET AND MAP
=====================================

1. Install Python 3.10 or newer.
2. Extract this ZIP file.
3. Open the extracted AI_Travel_Planner folder in VS Code.
4. Open Terminal > New Terminal.
5. Create a virtual environment (recommended):
   Windows: py -m venv venv
   Windows: venv\Scripts\activate
   Mac/Linux: python3 -m venv venv
6. Install packages:
   pip install -r requirements.txt
7. Optional Gemini AI setup:
   - Copy .env.example to a file named .env
   - Add your Gemini API key.
   - Install python-dotenv: pip install python-dotenv
   - Add `from dotenv import load_dotenv` and `load_dotenv()` at the top of app.py before reading environment variables.
   - Or set GEMINI_API_KEY in your terminal environment.
   Without an API key, the app uses a clearly labelled sample itinerary so the website still runs.
8. Start:
   py app.py
9. Open this address in Chrome:
   http://127.0.0.1:5000

LOGIN
- First open the website and choose Register to create an account.
- Then log in with your email and password.
- Passwords are stored as password hashes in the local users.json file.
- This is a classroom demo; use a test password, not a password you use elsewhere.

PAGES
- Home: enter destination, days, budget and interests.
- Itinerary: day-wise travel plan.
- Map: OpenStreetMap destination marker.
- Weather: 7-day Open-Meteo forecast.
- Budget: compare estimated cost with budget.
- Download: PDF and Markdown.

IMPORTANT
- Internet is needed for OpenStreetMap geocoding and Open-Meteo weather.
- Nominatim geocoding is rate-limited; this demo waits one second before each request.
- Weather forecast is up to 7 days and may not cover distant future trip dates.
- This is a student hackathon demo. Check all travel details and costs before an actual trip.

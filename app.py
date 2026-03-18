import base64
import os
import time
from google import genai
from google.genai import types
from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy

# ==============================
# 1. FLASK & DATABASE SETUP
# ==============================
app = Flask(__name__)
app.secret_key = "super_secret_hackathon_key"

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///legalmitra.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(50), nullable=False)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    session_name = db.Column(db.String(20), nullable=False)
    sender = db.Column(db.String(10), nullable=False)
    text = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.String(20), nullable=False)

with app.app_context():
    db.create_all()

# ==============================
# 3. GEMINI AI SETUP (NEW KEY)
# ==============================
# Using your provided key: AIzaSyAGWNRn4TlJ7tMDRLZP7lJ--9slhUwBKNY
client = genai.Client(api_key="AIzaSyAGWNRn4TlJ7tMDRLZP7lJ--9slhUwBKNY")

nyayabot_instructions = """
You are LegalMitra, an expert AI Legal Assistant built to educate Indian citizens.
FORMATTING RULES: Use HTML tags like <b>, <br>, <ul><li>. DO NOT use Markdown (**).
Your goals: explain Fundamental Rights, guide RTI filing, and simplify documents.
"""

# ==============================
# 4. RETRY LOGIC (The "Anti-Crash" Fix)
# ==============================
def generate_with_retry(model, contents, retries=3, delay=2):
    """Automatically retries the API call if it hits a quota limit."""
    for i in range(retries):
        try:
            return client.models.generate_content(model=model, contents=contents)
        except Exception as e:
            if ("429" in str(e) or "503" in str(e)) and i < retries - 1:
                print(f"Retry {i+1}/{retries} after {delay}s due to limit...")
                time.sleep(delay)
                continue
            raise e

# ==============================
# 5. ROUTES
# ==============================

@app.route("/")
def home():
    if 'user_id' in session:
        return render_template("chatBot.html")
    return render_template("index.html")

@app.route("/chatBot.html")
def chat_page():
    if 'user_id' not in session:
        return render_template("index.html")
    return render_template("chatBot.html")

@app.route("/login", methods=["POST"])
def login():
    username = request.json.get("username")
    password = request.json.get("password")
    user = User.query.filter_by(username=username).first()
    if user:
        if user.password == password:
            session['user_id'] = user.id
            return jsonify({"success": True})
        return jsonify({"success": False, "error": "Incorrect password."})
    else:
        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()
        session['user_id'] = new_user.id
        return jsonify({"success": True})

@app.route("/logout", methods=["POST"])
def logout():
    session.pop('user_id', None)
    return jsonify({"success": True})

@app.route("/get_history", methods=["GET"])
def get_history():
    if 'user_id' not in session:
        return jsonify({})
    messages = Message.query.filter_by(user_id=session['user_id']).all()
    history = {'today': [], 'yesterday': [], 'past1': [], 'past2': []}
    for msg in messages:
        if msg.session_name in history:
            history[msg.session_name].append({
                "sender": msg.sender, 
                "text": msg.text, 
                "time": msg.timestamp
            })
    return jsonify(history)

@app.route("/chat", methods=["POST"])
def chat():
    if 'user_id' not in session:
        return jsonify({"reply": "<b>Error:</b> Please login."})

    user_message = request.json.get("message", "")
    lang_code = request.json.get("language", "en")
    image_data = request.json.get("image", None)
    session_name = request.json.get("session_name", "today")
    timestamp = request.json.get("time", "12:00 PM")
    user_id = session['user_id']

    db.session.add(Message(user_id=user_id, session_name=session_name, sender="user", text=user_message, timestamp=timestamp))
    db.session.commit()

    language_map = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}
    target_language = language_map.get(lang_code, "English")

    try:
        full_prompt = f"{nyayabot_instructions}\n\nStrictly answer in {target_language}.\nUser: {user_message}"
        content_parts = [full_prompt]

        if image_data:
            if ',' in image_data:
                image_data = image_data.split(',')[1]
            content_parts.append(
                types.Part.from_bytes(data=base64.b64decode(image_data), mime_type="image/jpeg")
            )

        # Using our custom retry function here
        response = generate_with_retry(
            model="gemini-2.5-flash", # Using 1.5-flash for more stable free tier limits
            contents=content_parts
        )

        bot_reply = response.text
        db.session.add(Message(user_id=user_id, session_name=session_name, sender="bot", text=bot_reply, timestamp=timestamp))
        db.session.commit()

    except Exception as e:
        error_str = str(e)
        print("CRITICAL DEBUG ERROR:", error_str)
        if "429" in error_str:
            bot_reply = "<b>System Busy:</b> Quota reached. Please wait 60 seconds."
        else:
            bot_reply = "<b>Connection Error:</b> AI is currently unavailable. Please check your internet or retry."

    return jsonify({"reply": bot_reply})

if __name__ == "__main__":
    app.run(debug=True)
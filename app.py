from flask import Flask, render_template, request, jsonify, session
import google.generativeai as genai
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret123"  # required for session

# ✅ Gemini Setup
genai.configure(api_key="AIzaSyA0T4Q1tFAzDKkDWmtyDU1ssF26s9i2a3A")
model = genai.GenerativeModel("gemini-2.5-flash")

# In-memory chat history (you can replace with DB later)
chat_db = {
    "today": [],
    "yesterday": [],
    "past1": [],
    "past2": []
}

# Mock users database for auth
users_db = {}

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("chatBot.html")

@app.route("/welcome")
def welcome():
    return render_template("index.html")

@app.route("/chatBot.html")
def chat():
    return render_template("chatBot.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if username and password:
        if username in users_db:
            if users_db[username] == password:
                session["user"] = username
                return jsonify({"success": True})
            else:
                return jsonify({"success": False, "error": "Incorrect password"})
        else:
            # Auto Register
            users_db[username] = password
            session["user"] = username
            return jsonify({"success": True})
            
    return jsonify({"success": False, "error": "Username and password required"})

# ---------------- LOGOUT ----------------
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})

# ---------------- GET HISTORY ----------------
@app.route("/get_history", methods=["GET"])
def get_history():
    return jsonify(chat_db)

# ---------------- CHAT ----------------
@app.route("/chat", methods=["POST"])
def chat_api():
    # Enforce 3-question limit for guests
    if "user" not in session:
        count = session.get("guest_count", 0)
        if count >= 3:
            return jsonify({"require_login": True, "reply": "Please login to continue using LegalMitra."})
        session["guest_count"] = count + 1

    data = request.json

    message = data.get("message")
    language = data.get("language", "en")
    session_name = data.get("session_name", "today")
    time = data.get("time")

    try:
        # 🔥 Add language instruction
        prompt = f"""
        Answer in {language}.
        You are a helpful legal assistant for India.
        User question: {message}
        """

        response = model.generate_content(prompt)
        reply = response.text

        # Save in history
        chat_db[session_name].append({
            "sender": "user",
            "text": message,
            "time": time
        })

        chat_db[session_name].append({
            "sender": "bot",
            "text": reply,
            "time": datetime.now().strftime("%I:%M %p")
        })

        return jsonify({"reply": reply})

    except Exception as e:
        return jsonify({"reply": "Error: " + str(e)})

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
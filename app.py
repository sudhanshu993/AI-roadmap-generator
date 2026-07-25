from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path
from typing import Dict, List

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_file, session
from flask_cors import CORS

from secure_config import get_optional_env

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "users.db"
env_path = BASE_DIR / ".env"
if env_path.exists():
    try:
        load_dotenv(env_path, override=False)
    except UnicodeDecodeError:
        pass

app = Flask(__name__)
app.config.update(
    SECRET_KEY=get_optional_env("SECRET_KEY", "change-me-in-production"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("RAILWAY_ENVIRONMENT") is not None,
    JSON_SORT_KEYS=False,
)
app.secret_key = app.config["SECRET_KEY"]

allowed_origins = [
    origin.strip()
    for origin in get_optional_env("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")
    if origin.strip()
]
CORS(app, supports_credentials=True, origins=allowed_origins)


def get_youtube_api_key() -> str:
    return get_optional_env("YOUTUBE_API_KEY")


YOUTUBE_API_KEY = get_youtube_api_key()

POPULAR_CHANNELS = {
    "python": [
        {
            "name": "Corey Schafer",
            "views": "13M+",
            "likes": "500K+",
            "reason": "Excellent Python fundamentals and beginner-friendly teaching style",
            "url": "https://www.youtube.com/@coreyms",
        },
        {
            "name": "freeCodeCamp.org",
            "views": "21M+",
            "likes": "1M+",
            "reason": "Popular, well-structured tutorials for new learners",
            "url": "https://www.youtube.com/@freecodecamp",
        },
    ],
    "ai": [
        {
            "name": "DeepLearning.AI",
            "views": "2.7M+",
            "likes": "100K+",
            "reason": "High-quality AI, ML, and LLM learning content",
            "url": "https://www.youtube.com/@DeepLearningAI",
        },
        {
            "name": "Krish Naik",
            "views": "2.4M+",
            "likes": "90K+",
            "reason": "Strong practical AI and ML walkthroughs",
            "url": "https://www.youtube.com/@krishnaik06",
        },
    ],
    "machine-learning": [
        {
            "name": "StatQuest with Josh Starmer",
            "views": "1.7M+",
            "likes": "80K+",
            "reason": "Very easy-to-understand statistics and machine learning explanations",
            "url": "https://www.youtube.com/@statquest",
        },
        {
            "name": "Krish Naik",
            "views": "2.4M+",
            "likes": "90K+",
            "reason": "Hands-on ML tutorials and practical examples",
            "url": "https://www.youtube.com/@krishnaik06",
        },
    ],
    "llm": [
        {
            "name": "freeCodeCamp.org",
            "views": "21M+",
            "likes": "1M+",
            "reason": "Great beginner-friendly LLM and AI topic coverage",
            "url": "https://www.youtube.com/@freecodecamp",
        },
        {
            "name": "DeepLearning.AI",
            "views": "2.7M+",
            "likes": "100K+",
            "reason": "Strong educational material on generative AI and LLMs",
            "url": "https://www.youtube.com/@DeepLearningAI",
        },
    ],
    "prompt-engineering": [
        {
            "name": "DeepLearning.AI",
            "views": "2.7M+",
            "likes": "100K+",
            "reason": "Good concepts around prompt design and prompting workflows",
            "url": "https://www.youtube.com/@DeepLearningAI",
        },
        {
            "name": "freeCodeCamp.org",
            "views": "21M+",
            "likes": "1M+",
            "reason": "Accessible learning style with practical AI workflow examples",
            "url": "https://www.youtube.com/@freecodecamp",
        },
    ],
}

ROADMAP_LIBRARY = {
    "python": [
        "Learn Python basics: variables, functions, loops, and conditionals",
        "Understand file handling, lists, dictionaries, and object-oriented concepts",
        "Practice mini projects like calculator, to-do app, and automation scripts",
        "Study data handling with pandas and small real-world examples",
        "Build one portfolio project and share your code on GitHub",
    ],
    "ai": [
        "Understand AI, ML, deep learning, and generative AI at a high level",
        "Learn Python and the basics of statistics and probability",
        "Study datasets, preprocessing, and model evaluation concepts",
        "Explore beginner machine learning projects using scikit-learn",
        "Create a simple AI project and document what you learned",
    ],
    "machine-learning": [
        "Start with Python and basic math foundations",
        "Learn regression, classification, and how models are evaluated",
        "Use scikit-learn on small datasets and practice model tuning",
        "Understand supervised vs unsupervised learning with examples",
        "Finish with a mini project and explain the insights in a report",
    ],
    "llm": [
        "Understand what large language models are and how they respond",
        "Learn prompt structure, context, and output examples",
        "Practice basic API integration with OpenAI or Hugging Face",
        "Explore retrieval workflows and simple chatbot development",
        "Build a small chatbot or assistant and test different prompts",
    ],
    "prompt-engineering": [
        "Understand the difference between weak and strong prompts",
        "Learn role, context, output format, and examples in prompts",
        "Practice rewriting prompts to improve answer quality",
        "Explore prompting for summaries, analysis, and automation",
        "Create a reusable prompt library for common tasks",
    ],
}


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def normalize_topic(text: str) -> str:
    lowered = text.lower().strip()
    if "python" in lowered:
        return "python"
    if "machine learning" in lowered or "ml" in lowered:
        return "machine-learning"
    if "llm" in lowered or "generative" in lowered:
        return "llm"
    if "prompt" in lowered:
        return "prompt-engineering"
    if "ai" in lowered or "artificial" in lowered:
        return "ai"
    return "ai"


def get_top_channels(topic: str) -> List[dict]:
    key = normalize_topic(topic)
    return POPULAR_CHANNELS.get(key, POPULAR_CHANNELS["ai"])


def fetch_youtube_results(topic: str) -> List[dict]:
    api_key = get_youtube_api_key()
    if not api_key:
        return []

    try:
        response = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet",
                "q": f"{topic} beginner tutorial",
                "maxResults": 5,
                "type": "video",
                "key": api_key,
            },
            timeout=10,
        )
        response.raise_for_status()
        items = response.json().get("items", [])
        return [
            {
                "name": item.get("snippet", {}).get("channelTitle", "YouTube Channel"),
                "views": "Live Search",
                "likes": "Live Search",
                "reason": item.get("snippet", {}).get("title", "Popular beginner tutorial"),
                "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
            }
            for item in items
        ]
    except Exception:
        return []


init_db()


@app.get("/health")
def health():
    return jsonify({"status": "ok", "youtube_api_configured": bool(YOUTUBE_API_KEY)})


@app.get("/")
def root():
    return send_file(BASE_DIR / "index.html", mimetype="text/html")


@app.get("/api/me")
def current_user():
    username = session.get("username")
    if not username:
        return jsonify({"authenticated": False})
    return jsonify({"authenticated": True, "username": username})


@app.post("/api/register")
def register():
    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = (payload.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "This username already exists"}), 409
    finally:
        conn.close()

    session["username"] = username
    return jsonify({"message": "User registered successfully", "username": username})


@app.post("/api/login")
def login():
    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = (payload.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT username, password_hash FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    conn.close()

    if not row or row["password_hash"] != hash_password(password):
        return jsonify({"error": "Invalid username or password"}), 401

    session["username"] = row["username"]
    return jsonify({"message": "Login successful", "username": row["username"]})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully"})


@app.post("/api/youtube-search")
def youtube_search():
    payload = request.get_json(silent=True) or {}
    topic = (payload.get("topic") or "AI beginner").strip()
    if not topic:
        return jsonify({"error": "Please provide a topic"}), 400

    channels = fetch_youtube_results(topic)
    if not channels:
        channels = get_top_channels(topic)

    return jsonify({"topic": topic, "tutorials": channels})


@app.post("/api/roadmap")
def roadmap_api():
    payload = request.get_json(silent=True) or {}
    topic = (payload.get("topic") or "AI beginner").strip()
    level = (payload.get("level") or "Beginner").strip()

    if not topic:
        return jsonify({"error": "Please provide a topic"}), 400

    if not session.get("username"):
        return jsonify({"error": "Please login first to use the roadmap generator"}), 401

    key = normalize_topic(topic)
    roadmap = ROADMAP_LIBRARY.get(key, ROADMAP_LIBRARY["ai"])
    channels = fetch_youtube_results(topic)
    if not channels:
        channels = get_top_channels(topic)

    return jsonify(
        {
            "topic": topic,
            "level": level,
            "roadmap": roadmap,
            "tutorials": channels,
            "summary": f"This beginner-friendly roadmap helps you learn {topic} using a practical step-by-step path and curated YouTube learning sources.",
        }
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)


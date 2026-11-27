import os
import uuid

import pymysql
import requests
from flask import Flask, jsonify, make_response, render_template_string, request

app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Week 5 LLM Chat</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background-color: #111827;
      color: #e5e7eb;
      max-width: 760px;
      margin: 2.5rem auto;
      padding: 0 1rem;
      line-height: 1.5;
    }
    h1 {
      margin: 0 0 0.4rem 0;
      font-size: 1.6rem;
      font-weight: 600;
      color: #60a5fa;
    }
    .nav {
      margin-bottom: 1.25rem;
      font-size: 0.95rem;
      color: #93c5fd;
    }
    .nav a {
      color: #60a5fa;
      text-decoration: none;
    }
    .nav a:hover {
      color: #93c5fd;
      text-decoration: underline;
    }
    .nav span {
      margin: 0 0.5rem;
      color: #3b82f6;
    }
    #chat {
      border: 1px solid #1e3a8a;
      background-color: #0b1120;
      border-radius: 8px;
      padding: 1rem;
      min-height: 280px;
      max-height: 460px;
      overflow-y: auto;
      margin-bottom: 1rem;
    }
    .msg {
      margin: 0.6rem 0;
      padding: 0.65rem 0.85rem;
      border-radius: 6px;
      white-space: pre-wrap;
      font-size: 0.95rem;
    }
    .user {
      background-color: #172554;
      border: 1px solid #1d4ed8;
      color: #dbeafe;
    }
    .assistant {
      background-color: #111827;
      border: 1px solid #1e293b;
      color: #93c5fd;
    }
    form {
      display: flex;
      gap: 0.6rem;
    }
    input[type="text"] {
      flex: 1;
      padding: 0.65rem 0.85rem;
      font-size: 0.95rem;
      background-color: #0b1120;
      color: #e5e7eb;
      border: 1px solid #1d4ed8;
      border-radius: 6px;
      outline: none;
    }
    input[type="text"]:focus {
      border-color: #60a5fa;
    }
    input[type="text"]::placeholder {
      color: #6b7280;
    }
    button {
      padding: 0.65rem 1.25rem;
      font-size: 0.95rem;
      font-weight: 500;
      background-color: #1d4ed8;
      color: #eff6ff;
      border: 1px solid #2563eb;
      border-radius: 6px;
      cursor: pointer;
    }
    button:hover {
      background-color: #2563eb;
    }
  </style>
</head>
<body>
  <h1>Week 5 — Self-Hosted LLM Chat</h1>
  <p class="nav">
    <a href="health">Health (/viikko5/health)</a>
    <span>|</span>
    <a href="http://86.50.20.7/viikko4/">Week 4</a>
    <span>|</span>
    <a href="https://github.com/Matiastesti/Linux_administrations_kurssi" target="_blank" rel="noopener noreferrer">GitHub</a>
  </p>
  <div id="chat"></div>
  <form id="chat-form">
    <input id="prompt" type="text" placeholder="Type a message..." autocomplete="off" required>
    <button type="submit">Send</button>
  </form>
  <script>
    const basePath = window.location.pathname.endsWith("/")
      ? window.location.pathname
      : window.location.pathname + "/";
    const chatBox = document.getElementById("chat");
    const form = document.getElementById("chat-form");
    const input = document.getElementById("prompt");

    function addMessage(role, text) {
      const div = document.createElement("div");
      div.className = "msg " + role;
      const prefix = role === "user" ? "You: " : "Assistant: ";
      div.textContent = prefix + text;
      chatBox.appendChild(div);
      chatBox.scrollTop = chatBox.scrollHeight;
    }

    async function loadHistory() {
      const res = await fetch(basePath + "api/messages");
      const data = await res.json();
      chatBox.innerHTML = "";
      for (const m of data.messages) {
        addMessage(m.role, m.content);
      }
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = "";
      addMessage("user", text);
      const res = await fetch(basePath + "api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text })
      });
      const data = await res.json();
      addMessage("assistant", data.reply || data.error || "No response");
    });

    loadHistory();
  </script>
</body>
</html>
"""


def get_db():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def get_or_create_session(req):
    sid = req.cookies.get("v5_session")
    is_new = False
    if not sid:
        sid = str(uuid.uuid4())
        is_new = True
    return sid, is_new


def fetch_history(session_id):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT role, content FROM messages WHERE session_id = %s ORDER BY id ASC",
                (session_id,),
            )
            return cur.fetchall()
    finally:
        conn.close()


def save_message(session_id, role, content):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (%s, %s, %s)",
                (session_id, role, content),
            )
    finally:
        conn.close()


def ask_ollama(prompt):
    ollama_url = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "qwen2.5:0.5b")
    resp = requests.post(
        f"{ollama_url}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


@app.route("/")
@app.route("/viikko5/")
def index():
    sid, is_new = get_or_create_session(request)
    resp = make_response(render_template_string(HTML_PAGE))
    if is_new:
        resp.set_cookie("v5_session", sid, httponly=True, samesite="Lax", path="/")
    return resp


@app.route("/api/messages")
@app.route("/viikko5/api/messages")
def messages():
    sid, _ = get_or_create_session(request)
    if request.cookies.get("v5_session") is None:
        return jsonify({"messages": []})
    return jsonify({"messages": fetch_history(sid)})


@app.route("/api/chat", methods=["POST"])
@app.route("/viikko5/api/chat", methods=["POST"])
def chat():
    sid, is_new = get_or_create_session(request)
    data = request.get_json(silent=True) or {}
    user_msg = (data.get("message") or "").strip()
    if not user_msg:
        return jsonify({"error": "Empty message"}), 400

    save_message(sid, "user", user_msg)
    try:
        reply = ask_ollama(user_msg)
    except (requests.RequestException, ValueError, KeyError) as exc:
        reply = f"Model error: {exc}"
    save_message(sid, "assistant", reply)

    resp = make_response(jsonify({"reply": reply}))
    if is_new:
        resp.set_cookie("v5_session", sid, httponly=True, samesite="Lax", path="/")
    return resp


@app.route("/health")
@app.route("/viikko5/health")
def health():
    sha = os.environ.get("GIT_SHA", "unknown")
    return jsonify({"status": "ok", "commit": sha}), 200

import os
import uuid
import pymysql
import requests
from flask import Flask, jsonify, make_response, render_template_string, request

app = Flask(__name__)

HTML_PAGE = """<!DOCTYPE html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <title>Viikko 5 LLM Chat</title>
  <style>
    body { font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }
    #chat { border: 1px solid #ccc; padding: 1em; min-height: 240px; max-height: 450px; overflow-y: auto; margin-bottom: 1em; background: #fafafa; }
    .msg { margin: 0.5em 0; padding: 0.5em 0.75em; border-radius: 6px; white-space: pre-wrap; }
    .user { background: #e3f2fd; }
    .assistant { background: #eeeeee; }
    form { display: flex; gap: 0.5em; }
    input[type="text"] { flex: 1; padding: 0.6em; font-size: 1em; }
    button { padding: 0.6em 1.2em; font-size: 1em; cursor: pointer; }
  </style>
</head>
<body>
  <h1>Viikko 5 — Self-Hosted LLM Chat</h1>
  <p><a href="health">Health (/viikko5/health)</a> | <a href="http://86.50.20.7/viikko4/">Week 4</a></p>
  <div id="chat"></div>
  <form id="chat-form">
    <input id="prompt" type="text" placeholder="Kirjoita viesti..." autocomplete="off" required>
    <button type="submit">Lähetä</button>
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
      div.textContent = (role === "user" ? "Sinä: " : "Malli: ") + text;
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
      addMessage("assistant", data.reply || data.error || "Ei vastausta");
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
        return jsonify({"error": "Tyhjä viesti"}), 400

    save_message(sid, "user", user_msg)
    try:
        reply = ask_ollama(user_msg)
    except Exception as exc:
        reply = f"Mallivirhe: {exc}"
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

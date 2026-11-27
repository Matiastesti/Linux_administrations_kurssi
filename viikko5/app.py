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
    const input = document.getElementById

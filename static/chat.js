// chat.js - the chat interface. All "thinking" happens on the server (the rule engine).
// The browser keeps the conversation history and the small calculation "state" for this session.
(function () {
  "use strict";

  const STORAGE_KEY = "finbot-session";
  const messagesEl = document.getElementById("messages");
  const quickEl = document.getElementById("quick-replies");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("send-btn");
  const resetBtn = document.getElementById("reset-btn");

  // session = { history: [{role, text}], quick: [...], state: {...} }
  let session = loadSession();

  function loadSession() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
      if (saved && Array.isArray(saved.history)) return saved;
    } catch (e) { /* ignore corrupted storage */ }
    return { history: [], quick: [], state: {} };
  }

  function saveSession() {
    try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session)); } catch (e) { /* storage full/blocked */ }
  }

  // Escape HTML first (prevents XSS), then allow only **bold** and line breaks.
  function formatText(text) {
    const escaped = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    return escaped.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");
  }

  function render() {
    messagesEl.innerHTML = "";
    session.history.forEach(function (m) {
      const div = document.createElement("div");
      div.className = "msg " + m.role;
      div.innerHTML = formatText(m.text);
      messagesEl.appendChild(div);
    });
    messagesEl.scrollTop = messagesEl.scrollHeight;

    quickEl.innerHTML = "";
    (session.quick || []).forEach(function (label) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = label;
      btn.addEventListener("click", function () { send(label); });
      quickEl.appendChild(btn);
    });
  }

  function addBotReply(data) {
    session.history.push({ role: "bot", text: data.reply });
    session.quick = data.quick_replies || [];
    session.state = data.state || {};
    saveSession();
    render();
  }

  function setBusy(busy) {
    sendBtn.disabled = busy;
    input.disabled = busy;
    if (!busy) input.focus();
  }

  async function post(url, options) {
    const response = await fetch(url, options);
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  async function send(text) {
    text = (text || "").trim();
    if (!text) return;
    session.history.push({ role: "user", text: text });
    session.quick = [];
    render();
    input.value = "";
    setBusy(true);
    try {
      const data = await post("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, state: session.state }),
      });
      addBotReply(data);
    } catch (err) {
      // Network or server problem: show a message, keep the app usable
      session.history.push({ role: "bot", text: "⚠️ I couldn't reach the server. Please check your connection and try again." });
      saveSession();
      render();
    } finally {
      setBusy(false);
    }
  }

  async function startConversation() {
    session = { history: [], quick: [], state: {} };
    try {
      addBotReply(await post("/api/welcome"));
    } catch (err) {
      session.history.push({ role: "bot", text: "⚠️ I couldn't load the welcome message. Please refresh the page." });
      render();
    }
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    send(input.value);
  });
  resetBtn.addEventListener("click", startConversation);

  if (session.history.length) render(); else startConversation();
})();

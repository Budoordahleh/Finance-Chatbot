"""
app.py - the web interface (Flask). It only moves data between the browser and the engine.

Run locally:   python app.py          -> http://127.0.0.1:5000
Production:    gunicorn app:app       (see Procfile)
"""
import logging
import os

from flask import Flask, jsonify, render_template, request

from chatbot import FinanceChatbot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(rules_path=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024  # reject requests bigger than 10 KB
    bot = FinanceChatbot(rules_path) if rules_path else FinanceChatbot()

    @app.get("/")
    def index():
        return render_template("index.html", bot_name=bot.meta.get("bot_name", "FinBot"))

    @app.get("/api/welcome")
    def welcome():
        return jsonify(bot.welcome())

    @app.post("/api/chat")
    def chat():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or "message" not in data:
            return jsonify({"error": "Send JSON like {\"message\": \"...\", \"state\": {}}"}), 400
        return jsonify(bot.reply(data["message"], data.get("state")))

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "rules": len(bot.rules)})

    # Friendly JSON errors instead of crashes / HTML error pages for API calls
    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(405)
    def bad_method(_):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(413)
    def too_big(_):
        return jsonify({"error": "Request too large"}), 413

    @app.errorhandler(500)
    def server_error(_):
        return jsonify({"error": "Internal server error"}), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )

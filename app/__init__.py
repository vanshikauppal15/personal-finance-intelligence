from flask import Flask, jsonify, render_template
from app.config import Config


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    from app.routes import api
    app.register_blueprint(api)

    @app.route("/")
    def home():
        return render_template("index.html")

    @app.route("/health")
    def health_check():
        return {"status": "ok", "message": "Personal Finance Intelligence API running"}

    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify(error="That file is too large. The limit is 5 MB."), 413

    return app
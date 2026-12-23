from flask import Flask, jsonify, render_template, request
from app.config import Config

# What the browser is allowed to load. Scripts only from this site, fonts from Google Fonts,
# and the page may only talk back to this site.
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self' data:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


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

    @app.after_request
    def add_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        if request.path.startswith("/api/"):
            # Results contain financial data, so browsers and proxies must not keep a copy
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
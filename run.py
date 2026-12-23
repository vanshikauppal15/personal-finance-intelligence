import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode shows detailed error pages, so it must never be on in production.
    # Switch it on locally by putting FLASK_DEBUG=1 in your .env file.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
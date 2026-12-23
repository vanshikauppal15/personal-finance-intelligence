import glob
import io
import logging
import tempfile
from unittest import mock

from app import create_app

app = create_app()
client = app.test_client()
results = []


def check(label, passed):
    results.append(passed)
    print(("PASS  " if passed else "FAIL  ") + label)


def post(content, name="statement.csv"):
    return client.post("/api/upload", data={"file": (io.BytesIO(content), name)},
                       content_type="multipart/form-data")


class Collect(logging.Handler):
    def __init__(self):
        super().__init__()
        self.text = ""

    def emit(self, record):
        self.text += self.format(record) + "\n"


# 1. Security headers on the page
page = client.get("/")
check("page sends a Content-Security-Policy", "default-src 'self'" in page.headers.get("Content-Security-Policy", ""))
check("page blocks scripts from other sites", "script-src 'self'" in page.headers["Content-Security-Policy"])
check("page cannot be framed by other sites", page.headers.get("X-Frame-Options") == "DENY")
check("page stops content-type sniffing", page.headers.get("X-Content-Type-Options") == "nosniff")
check("page sends no referrer", page.headers.get("Referrer-Policy") == "no-referrer")

# 2. API responses must not be cached, on success and on errors
good = post(open("data/sample_12_months.csv", "rb").read())
bad = post(b"hello", "notes.txt")
check("successful analysis is marked no-store", good.status_code == 200 and good.headers.get("Cache-Control") == "no-store")
check("error responses are marked no-store", bad.status_code == 400 and bad.headers.get("Cache-Control") == "no-store")

# 3. A crash must not leak the file's content into the response or the logs
SECRET = "SECRET-NAME-4111-1111-9999"
collector = Collect()
app.logger.addHandler(collector)
temp_before = set(glob.glob(tempfile.gettempdir() + "/*.csv"))
with mock.patch("app.routes.run_pipeline", side_effect=RuntimeError(f"failed on {SECRET}")):
    crash = post(b"Date,Description,Amount\n2026-01-01,x,-1\n")
app.logger.removeHandler(collector)

check("a crash returns a generic 500 message", crash.status_code == 500 and "Something went wrong" in crash.get_json()["error"])
check("the crash response does not include the data", SECRET not in crash.get_data(as_text=True))
check("the crash is logged without the data", "RuntimeError" in collector.text and SECRET not in collector.text)
leftover = set(glob.glob(tempfile.gettempdir() + "/*.csv")) - temp_before
check("the uploaded file is deleted even after a crash", len(leftover) == 0)

# 4. Debug mode is off unless asked for
check("debug mode is off by default", app.debug is False)

print("\nAll privacy checks passed." if all(results) else "\nSOME CHECKS FAILED.")
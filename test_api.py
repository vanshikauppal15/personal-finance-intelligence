import glob
import io
import tempfile

from app import create_app

app = create_app()
client = app.test_client()


def show(label, response, expected_status):
    verdict = "PASS" if response.status_code == expected_status else "FAIL"
    message = response.get_json().get("error", "") if response.is_json else ""
    print(f"{verdict}  {label}: {response.status_code} {message}")


def upload(content, filename):
    data = {"file": (io.BytesIO(content), filename)} if content is not None else {}
    return client.post("/api/upload", data=data, content_type="multipart/form-data")


temp_before = set(glob.glob(tempfile.gettempdir() + "/*.csv"))

show("health check", client.get("/health"), 200)
show("start page", client.get("/"), 200)

with open("data/sample_12_months.csv", "rb") as f:
    good = upload(f.read(), "statement.csv")
show("valid statement", good, 200)
body = good.get_json()
print("      sections:", list(body.keys()))
print("      forecast:", body["forecast"]["method"], body["forecast"]["predicted"])

show("no file sent", upload(None, None), 400)
show("wrong file type", upload(b"hello", "notes.txt"), 400)
show("empty CSV", upload(b"", "empty.csv"), 400)
show("missing columns", upload(b"name,city\nA,B\n", "wrong.csv"), 400)
show("only 2 months of data", upload(b"Date,Description,Amount\n2026-01-05,Swiggy,-200\n2026-02-05,Uber,-150\n", "short.csv"), 200)
show("file over 5 MB", upload(b"a" * (6 * 1024 * 1024), "big.csv"), 413)

leftover = set(glob.glob(tempfile.gettempdir() + "/*.csv")) - temp_before
print("\nTemporary files left behind:", len(leftover)) 
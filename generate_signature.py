import hmac
import hashlib
import base64
import time
import json
import os
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_SECRET = os.getenv("JUNCTION_WEBHOOK_SECRET", "")

with open("tests/test_payload.json", "rb") as f:
    body = f.read()

msg_id = "msg_test_123"
timestamp = str(int(time.time()))

signed_content = f"{msg_id}.{timestamp}.{body.decode('utf-8')}"
secret_bytes = base64.b64decode(WEBHOOK_SECRET.split("_", 1)[1])

signature = base64.b64encode(
    hmac.new(secret_bytes, signed_content.encode("utf-8"), hashlib.sha256).digest()
).decode("utf-8")

print("svix-id:", msg_id)
print("svix-timestamp:", timestamp)
print("svix-signature:", f"v1,{signature}")
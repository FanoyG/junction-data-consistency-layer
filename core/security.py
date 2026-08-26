import hmac
import hashlib
import base64
from fastapi import Request, HTTPException, status
from core.config import settings

async def verify_junction_signature(request: Request):
    # 1. Capture the explicit Svix tracking headers from the request
    msg_id = request.headers.get("svix-id")
    timestamp = request.headers.get("svix-timestamp")
    signature_header = request.headers.get("svix-signature")

    # If any header is missing, fail immediately
    if not (msg_id and timestamp and signature_header):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing required Svix cryptographic signature headers."
        )

    # 2. Extract the raw bytes of the request body BEFORE FastAPI parses it
    body_bytes = await request.body()
    body_str = body_bytes.decode("utf-8")

    # 3. Reconstruct the exact string context that Svix signed
    signed_content = f"{msg_id}.{timestamp}.{body_str}"

    try:
        # 4. Strip the 'whsec_' prefix and decode the base64 key material
        raw_secret_string = settings.JUNCTION_WEBHOOK_SECRET
        if raw_secret_string.startswith("whsec_"):
            raw_secret_string = raw_secret_string.split("_", 1)[1]
            
        secret_bytes = base64.b64decode(raw_secret_string)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: Invalid webhook secret token key format."
        )

    # 5. Compute the expected signature hash using HMAC-SHA256
    computed_digest = hmac.new(
        secret_bytes, 
        signed_content.encode("utf-8"), 
        hashlib.sha256
    ).digest()
    
    expected_signature = base64.b64encode(computed_digest).decode("utf-8")

    # 6. Check all signatures in the header (Svix format: "v1,sig1 v1,sig2")
    is_valid = False
    for sig_part in signature_header.split(" "):
        if sig_part.startswith("v1,"):
            actual_sig = sig_part.split(",", 1)[1]
            # Use constant-time comparison to prevent timing attacks
            if hmac.compare_digest(expected_signature, actual_sig):
                is_valid = True
                break

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cryptographic signature header. Webhook request rejected."
        )

    return True

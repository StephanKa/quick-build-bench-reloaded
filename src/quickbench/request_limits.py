from __future__ import annotations

import hashlib
import hmac

from flask import current_app, request

from quickbench.db import consume_rate_limit


def rate_limited() -> bool:
    address = (request.remote_addr or "unknown").encode()
    client_key = hmac.new(current_app.config["SECRET_KEY"].encode(), address, hashlib.sha256).hexdigest()
    return not consume_rate_limit(
        current_app.config["DATABASE"],
        client_key,
        int(current_app.config["RATE_LIMIT"]),
        int(current_app.config["RATE_WINDOW"]),
    )

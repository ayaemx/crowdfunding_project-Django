"""One id per request, one log line per request, and a security event stream.

Production logs are JSON, one object per line, so a log platform or a SIEM (Wazuh rules
are in ops/wazuh) can use them without parsing rules. What is deliberately NOT logged:
query strings (activation and reset links carry tokens there), request bodies, cookies,
and plain email addresses (an account appears as a keyed hash: `account`).
"""

import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

from django.conf import settings
from django.db import connection
from django.utils.crypto import salted_hmac

from .network import client_ip

request_id: ContextVar[str] = ContextVar("request_id", default="-")
access_log = logging.getLogger("ezwa.access")
security_log = logging.getLogger("ezwa.security")

# Paths no page of ours links to: whoever asks for them is a scanner.
PROBES = (".env", ".git/", ".aws/", "wp-login", "wp-admin", "xmlrpc.php", "phpmyadmin", ".sqlite3", "phpinfo", "cgi-bin/")


def pseudonym(email: str) -> str:
    """The same account always gives the same code, and the code can't be turned back
    into an address without the server's key."""
    return salted_hmac("ezwa.log.account", email.strip().lower(), algorithm="sha256").hexdigest()[:16]


def security_event(name, request, *, account=None, level=logging.WARNING, **details):
    user = getattr(request, "user", None)
    data = {"event": name, "ip": client_ip(request), "path": request.path, **details}
    if account:
        data["account"] = pseudonym(account)
    elif user is not None and user.is_authenticated:
        data["account"] = pseudonym(user.email)
    security_log.log(level, name, extra={"data": data})


class JsonFormatter(logging.Formatter):
    def format(self, record):
        row = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "app": "ezwa",
            "log": record.name,
            "message": record.getMessage(),
            "request_id": request_id.get(),
            **getattr(record, "data", {}),
        }
        if record.exc_info:
            row["exception"] = self.formatException(record.exc_info)
        # json.dumps escapes newlines, so user input can't forge a second log line.
        return json.dumps(row, ensure_ascii=False, default=str)


class RequestLogMiddleware:
    """Outermost middleware: times the whole request and counts its database queries."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rid = uuid.uuid4().hex[:16]  # always ours: an id sent by the client could be forged
        token = request_id.set(rid)
        queries = 0

        def count(execute, sql, params, many, context):
            nonlocal queries
            queries += 1
            return execute(sql, params, many, context)

        start = time.perf_counter()
        try:
            with connection.execute_wrapper(count):
                response = self.get_response(request)
            ms = round((time.perf_counter() - start) * 1000, 1)
            response.headers["X-Request-ID"] = rid
            if response.status_code == 429:
                security_event("rate_limited", request)
            if response.status_code == 403:
                security_event("forbidden", request)  # someone else's data, a staff page, or a CSRF failure
            if response.status_code >= 400 and any(p in request.path.lower() for p in PROBES):
                security_event("probe", request)
            if request.path not in settings.QUIET_PATHS:
                access_log.log(
                    logging.WARNING if response.status_code >= 500 or ms > settings.SLOW_REQUEST_MS else logging.INFO,
                    "%s %s %s", request.method, request.path, response.status_code,
                    extra={"data": {
                        "method": request.method, "path": request.path, "status": response.status_code,
                        "ms": ms, "queries": queries, "ip": client_ip(request),
                    }},
                )  # fmt: skip
            return response
        finally:
            request_id.reset(token)

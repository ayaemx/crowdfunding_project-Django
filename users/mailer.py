"""Send email after the response, off the request thread.

Two reasons: the visitor doesn't wait for the mail server, and the time a request takes
no longer tells an outsider whether an address has an account (only known addresses
get an email). There is no queue on the free plan: a restart in those seconds loses the
message, and the person can ask for it again.
"""

import contextvars
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import transaction

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mail")


def later(send, *args):
    if not settings.MAIL_IN_BACKGROUND:
        return send(*args)
    context = contextvars.copy_context()  # keeps the request id in the log line
    transaction.on_commit(lambda: _pool.submit(context.run, send, *args))

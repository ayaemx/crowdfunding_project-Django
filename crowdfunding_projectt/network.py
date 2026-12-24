"""Who is really on the other end of the connection.

Behind a proxy, REMOTE_ADDR is the proxy and X-Forwarded-For is a list that starts
with whatever the *client* wrote. Trusting that list means one forged header per
request gives an attacker a "new" address each time, and every per-IP limit is gone.

So only one header is believed: the one named in CLIENT_IP_HEADER, which the platform's
own edge overwrites on every request (Cloudflare's CF-Connecting-IP, which sits in front
of Render). With no header configured, the socket address is used.
"""

import ipaddress

from django.conf import settings


def parse_ip(value):
    try:
        ip = ipaddress.ip_address((value or "").strip())
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def client_ip(request) -> str:
    ip = None
    if settings.CLIENT_IP_HEADER:
        ip = parse_ip(request.headers.get(settings.CLIENT_IP_HEADER))
    ip = ip or parse_ip(request.META.get("REMOTE_ADDR"))
    return str(ip) if ip else "unknown"


def client_network(request) -> str:
    """What rate limits count by. One IPv6 customer usually holds a whole /64 (2^64
    addresses), so counting single IPv6 addresses would limit nobody."""
    ip = parse_ip(client_ip(request))
    if ip is None:
        return "unknown"
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)

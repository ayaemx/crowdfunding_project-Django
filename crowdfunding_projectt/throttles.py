"""DRF's rate limits, counting by the client's real network (see network.py)."""

from rest_framework import throttling

from .network import client_network


class RealClient:
    def get_ident(self, request):
        return client_network(request)


class AnonThrottle(RealClient, throttling.AnonRateThrottle):
    pass


class UserThrottle(RealClient, throttling.UserRateThrottle):
    pass


class ScopedThrottle(RealClient, throttling.ScopedRateThrottle):
    pass

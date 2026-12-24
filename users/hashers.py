from django.contrib.auth.hashers import Argon2PasswordHasher


class LeanArgon2Hasher(Argon2PasswordHasher):
    """Argon2id at OWASP's baseline (19 MiB, 2 passes, 1 lane). Django's default uses
    100 MiB per check, so five people signing in at once would exhaust a 512 MB server."""

    time_cost = 2
    memory_cost = 19_456
    parallelism = 1

import hashlib
import secrets

from django.core.cache import cache
from django.db.models import Count, Q, QuerySet

from apps.auths.models import User

OTP_TTL_SECONDS = 10 * 60
OTP_MAX_ATTEMPTS = 5

def _otp_key(email: str) -> str:
    return f"auths: otp{email}"


def _attempts_key(email:str) -> str:
    return f"auths:otp-attempts:{email}"


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()

def create_otp(email: str) -> str:
    """Generate a 6-digit code, keep only its hash in Redis for 10 minutes."""

    code = f"{secrets.randbelow(1_000_000):06d}"
    cache.set(_otp_key(email), _hash_code(code), timeout=OTP_TTL_SECONDS)
    cache.delete(_attempts_key(email))
    return code

def verify_otp(email: str, code: str) -> bool:
    """Check the code. After 5 wrong tries the code is burned."""

    stored: str | None = cache.get(_otp_key(email))
    if stored is None:
        return False

    cache.add(_attempts_key(email), 0, timeout=OTP_TTL_SECONDS)
    attempts = cache.incr(_attempts_key(email))
    if attempts > OTP_MAX_ATTEMPTS:
        cache.delete_many([_otp_key(email), _attempts_key(email)])
        return False

    if not secrets.compare_digest(stored, _hash_code(code)):
        return False

    cache.delete_many([_otp_key(email), _attempts_key(email)])
    return True


def get_users_with_stats() -> QuerySet[User]:
    """Active users with counters in one SQL query."""

    return User.objects.filter(is_active=True).annotate(
        courses_count=Count(
            "courses",
            filter=Q(courses__deleted_at__isnull=True),
            distinct=True,
        ),
        enrollments_count=Count(
            "enrollments",
            filter=Q(enrollments__deleted_at__isnull=True),
            distinct=True,
        ),
    )


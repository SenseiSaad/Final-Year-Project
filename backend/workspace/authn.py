"""Sessions: short access token plus rotating refresh token, both in HttpOnly cookies."""

import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.utils import timezone

from .models import RefreshToken, PasswordResetToken

ACCESS_TTL = 15 * 60
REFRESH_TTL = 14 * 24 * 3600
RESET_TTL = 3600
INVITE_TTL = 72 * 3600
ACCESS_COOKIE, REFRESH_COOKIE = "dt_access", "dt_refresh"
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "docutrust"
LOGIN_LIMIT, IP_LIMIT, WINDOW = 5, 40, 15 * 60


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(raw):
    return hashlib.sha256((raw or "").encode()).hexdigest()


def _pw_stamp(user):
    return hashlib.sha256(user.password.encode()).hexdigest()[:16]


def make_access(user):
    return signing.dumps({"u": user.pk, "p": _pw_stamp(user)}, salt="dt.access")


def user_from_access(raw):
    from django.contrib.auth import get_user_model

    try:
        data = signing.loads(raw, salt="dt.access", max_age=ACCESS_TTL)
        user = get_user_model().objects.filter(pk=data["u"], is_active=True).first()
    except (signing.BadSignature, KeyError, TypeError):
        return None
    return user if user and data.get("p") == _pw_stamp(user) else None


def issue_refresh(user, family=None):
    raw = new_token()
    RefreshToken.objects.create(
        user=user, token_hash=hash_token(raw), family=family or uuid.uuid4().hex,
        expires_at=timezone.now() + timedelta(seconds=REFRESH_TTL),
    )
    return raw


def rotate_refresh(raw):
    """Return (user, new_refresh) or None. A reused token revokes its whole family."""
    row = RefreshToken.objects.select_related("user").filter(token_hash=hash_token(raw)).first()
    if row is None:
        return None
    now = timezone.now()
    if row.revoked_at is not None:
        RefreshToken.objects.filter(family=row.family, revoked_at=None).update(revoked_at=now)
        return None
    if row.expires_at <= now or not row.user.is_active:
        return None
    row.revoked_at = now
    row.save(update_fields=["revoked_at"])
    return row.user, issue_refresh(row.user, row.family)


def revoke_user_sessions(user):
    RefreshToken.objects.filter(user=user, revoked_at=None).update(revoked_at=timezone.now())


def create_reset_token(user):
    raw = new_token()
    PasswordResetToken.objects.create(user=user, token_hash=hash_token(raw), expires_at=timezone.now() + timedelta(seconds=RESET_TTL))
    return raw


def set_cookies(response, user, refresh=None):
    secure = not settings.DEBUG
    same_site = settings.AUTH_COOKIE_SAMESITE
    response.set_cookie(ACCESS_COOKIE, make_access(user), max_age=ACCESS_TTL, httponly=True, samesite=same_site, secure=secure, path="/")
    if refresh:
        response.set_cookie(REFRESH_COOKIE, refresh, max_age=REFRESH_TTL, httponly=True, samesite=same_site, secure=secure, path="/api/workspace/auth/")
    return response


def clear_cookies(response):
    response.delete_cookie(ACCESS_COOKIE, path="/", samesite=settings.AUTH_COOKIE_SAMESITE)
    response.delete_cookie(REFRESH_COOKIE, path="/api/workspace/auth/", samesite=settings.AUTH_COOKIE_SAMESITE)
    return response


def client_ip(request):
    """The visitor's address. Behind trusted proxies, count back from the end of X-Forwarded-For.

    Each trusted proxy appends the address it received the request from, so with N of them the visitor is the
    Nth entry from the right. Anything the visitor wrote themselves sits further left and is ignored.
    """
    secret = settings.ORIGIN_SECRET
    if secret and hmac.compare_digest(request.headers.get("X-Origin-Verify", "").encode(), secret.encode()):
        # The website's proxy saw the visitor's real address and vouches for it with the shared secret
        forwarded = request.headers.get("X-Client-IP", "").strip()
        if forwarded:
            return forwarded[:64]
    hops = settings.TRUSTED_PROXY_HOPS
    if hops > 0:
        chain = [part.strip() for part in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if part.strip()]
        if len(chain) >= hops:
            return chain[-hops]
    return request.META.get("REMOTE_ADDR", "")


def _keys(email, ip):
    return [f"login:{hashlib.sha256((email.lower() + '|' + ip).encode()).hexdigest()}", f"loginip:{ip}"]


def throttled(email, ip):
    k_user, k_ip = _keys(email, ip)
    return cache.get(k_user, 0) >= LOGIN_LIMIT or cache.get(k_ip, 0) >= IP_LIMIT


def record_failure(email, ip):
    for key in _keys(email, ip):
        cache.add(key, 0, WINDOW)
        cache.incr(key)


def clear_failures(email, ip):
    cache.delete(_keys(email, ip)[0])

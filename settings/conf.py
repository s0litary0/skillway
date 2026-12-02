from datetime import timedelta
from decouple import config


SECRET_KEY = config("SKILLWAY_SECRET_KEY", cast=str)
ENV_ID = config("SKILLWAY_ENV_ID", cast=str)


# -----------------------------------------------------
# Django REST Framework
# -----------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        # TODO: change to IsAuthenticated
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    )
}

# -----------------------------------------------------
# Simple JWT settings
# -----------------------------------------------------
ACCESS_TOKEN_LIFETIME: timedelta = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME: timedelta = timedelta(days=1)

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": ACCESS_TOKEN_LIFETIME,
    "REFRESH_TOKEN_LIFETIME": REFRESH_TOKEN_LIFETIME,
    "SIGNING_KEY": SECRET_KEY,
    # "AUTH_HEADER_TYPES": ("JWT",), 
}

# -----------------------------------------------------
# Redis
# -----------------------------------------------------
# REDIS_URL = config("SKILLWAY_REDIS_URL", cast=str)

REDIS_URL = config(
    "SKILLWAY_REDIS_URL", default="redis://localhost:6379/0", cast=str
)
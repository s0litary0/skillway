from decouple import config


SECRET_KEY = config("SKILLWAY_SECRET_KEY", cast=str)
ENV_ID = config("SKILLWAY_ENV_ID", cast=str)


# -----------------------------------------------------
# Django RESTFramework
# -----------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny"
    ],
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    )
}

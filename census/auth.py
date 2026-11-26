import hmac

from census.settings import settings


def credentials_match(username: str, password: str) -> bool:
    """Shared demo login. Both values come from APP_USERNAME and APP_PASSWORD."""
    expected_user = settings.app_username
    expected_password = settings.app_password
    if not expected_user or not expected_password:
        return False
    user_ok = hmac.compare_digest(username.encode(), expected_user.encode())
    password_ok = hmac.compare_digest(password.encode(), expected_password.encode())
    return user_ok and password_ok

from repo import get_user

GUEST = {"name": "guest"}


def greet(user_id):
    user = get_user(user_id) or GUEST
    return f"Hello, {user['name']}"

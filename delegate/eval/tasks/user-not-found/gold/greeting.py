from repo import UserNotFound, get_user

GUEST = {"name": "guest"}


def greet(user_id):
    try:
        user = get_user(user_id)
    except UserNotFound:
        user = GUEST
    return f"Hello, {user['name']}"

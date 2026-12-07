from repo import get_user as lookup


def is_admin(user_id):
    user = lookup(user_id)
    if user is None:
        return False
    return user["admin"]

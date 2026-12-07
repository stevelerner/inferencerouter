from repo import UserNotFound, get_user as lookup


def is_admin(user_id):
    try:
        return lookup(user_id)["admin"]
    except UserNotFound:
        return False

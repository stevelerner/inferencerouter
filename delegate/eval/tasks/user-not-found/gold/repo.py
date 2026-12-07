USERS = {1: {"name": "Ada", "balance": 30, "admin": True}, 2: {"name": "Bob", "balance": 0, "admin": False}}


class UserNotFound(KeyError):
    pass


def get_user(user_id):
    try:
        return USERS[user_id]
    except KeyError:
        raise UserNotFound(user_id) from None

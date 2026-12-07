USERS = {1: {"name": "Ada", "balance": 30, "admin": True}, 2: {"name": "Bob", "balance": 0, "admin": False}}


def get_user(user_id):
    return USERS.get(user_id)

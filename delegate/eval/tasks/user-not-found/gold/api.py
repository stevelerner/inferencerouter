from repo import UserNotFound, get_user


def show(user_id):
    try:
        user = get_user(user_id)
    except UserNotFound:
        return 404, {"error": "no such user"}
    return 200, {"name": user["name"]}

from repo import get_user


def show(user_id):
    user = get_user(user_id)
    if not user:
        return 404, {"error": "no such user"}
    return 200, {"name": user["name"]}

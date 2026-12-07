import repo


def total_due(user_ids):
    total = 0
    for user_id in user_ids:
        try:
            total += repo.get_user(user_id)["balance"]
        except repo.UserNotFound:
            pass
    return total

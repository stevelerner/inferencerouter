import repo


def total_due(user_ids):
    return sum(u["balance"] for u in map(repo.get_user, user_ids) if u)

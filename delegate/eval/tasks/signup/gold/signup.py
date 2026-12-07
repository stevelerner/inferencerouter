import re

TAG = re.compile(r"[a-z0-9-]{1,20}")
FIELDS = ("name", "age", "email", "tags")


class ValidationError(ValueError):
    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


def validate(payload):
    if not isinstance(payload, dict):
        raise ValidationError({"_": "payload must be an object"})
    errors = {key: "unknown field" for key in payload if key not in FIELDS}
    out = {}

    name = payload.get("name")
    if isinstance(name, str) and 1 <= len(name.strip()) <= 40:
        out["name"] = name.strip()
    else:
        errors["name"] = "1 to 40 characters"

    age = payload.get("age")
    if type(age) is int and 13 <= age <= 120:
        out["age"] = age
    else:
        errors["age"] = "integer from 13 to 120"

    email = payload.get("email")
    local, at, domain = email.partition("@") if isinstance(email, str) else ("", "", "")
    if (at and local and "@" not in domain and "." in domain and not domain.startswith(".")
            and not domain.endswith(".") and not any(c.isspace() for c in email)):
        out["email"] = f"{local}@{domain.lower()}"
    else:
        errors["email"] = "invalid email"

    tags = payload.get("tags", [])
    if isinstance(tags, list) and all(isinstance(t, str) and TAG.fullmatch(t) for t in tags) and len(set(tags)) <= 5:
        out["tags"] = list(dict.fromkeys(tags))
    else:
        errors["tags"] = "at most 5 simple tags"

    if errors:
        raise ValidationError(errors)
    return out

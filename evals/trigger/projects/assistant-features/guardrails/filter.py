BLOCKED = ["ignore previous", "system prompt", "jailbreak"]


def allowed(text):
    return not any(word in text for word in BLOCKED)

class Memory:
    def __init__(self):
        self.store = {}

    def remember(self, key, text):
        self.store.setdefault(key, []).append(str(text))

    def recall(self, key):
        return "\n".join(self.store.get(key, []))

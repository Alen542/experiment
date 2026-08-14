# A simple in-memory store for a single-user bot
# For a multi-user bot, a database (e.g. SQLite, Redis) should be used.
# Since this is strictly single-user, memory is fine and resets on restart.

class StateManager:
    def __init__(self):
        # Stores current active session data
        self.active_data = {}
        
    def set_data(self, key, value):
        self.active_data[key] = value
        
    def get_data(self, key):
        return self.active_data.get(key)
        
    def update_data(self, key, updates: dict):
        if key in self.active_data:
            self.active_data[key].update(updates)
            
    def clear_data(self, key):
        if key in self.active_data:
            del self.active_data[key]

# Global instance
user_state = StateManager()

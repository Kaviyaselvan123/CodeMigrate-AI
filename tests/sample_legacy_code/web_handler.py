# -*- coding: utf-8 -*-
"""
Legacy Web Handler (Python 2 style)
Simulates a basic web request handler with ORM-like models.
Demonstrates database/schema awareness (Feature 14).
"""

import sys
import json

# Simulated ORM base (Feature 14 detection)
class Model:
    """Base ORM model class (simulated)."""
    pass


class User(Model):
    """User model — should be flagged as ORM model (Feature 14)."""
    
    def __init__(self, user_id, username, email):
        self.user_id = user_id
        self.username = username
        self.email = email
        self.is_active = True
    
    def __repr__(self):
        return "User(%s, %s)" % (self.user_id, self.username)
    
    def to_dict(self):
        return {
            "id": self.user_id,
            "username": self.username,
            "email": self.email,
            "active": self.is_active,
        }


class UserRepository:
    """Handles user data operations with raw SQL (Feature 14)."""
    
    def __init__(self):
        self._users = {}
        self._next_id = 1
    
    def create_user(self, username, email):
        """Create a new user."""
        # Raw SQL query (Feature 14 — should be flagged)
        query = "INSERT INTO users (username, email) VALUES ('%s', '%s')" % (username, email)
        print "Executing SQL:", query
        
        user = User(self._next_id, username, email)
        self._users[self._next_id] = user
        self._next_id = self._next_id + 1
        print "Created user:", user
        return user
    
    def find_user(self, user_id):
        """Find user by ID."""
        query = "SELECT * FROM users WHERE id = %d" % user_id
        print "Executing SQL:", query
        
        if self._users.has_key(user_id):
            return self._users[user_id]
        return None
    
    def list_users(self):
        """List all active users."""
        query = "SELECT * FROM users WHERE is_active = 1"
        print "Executing SQL:", query
        
        active = []
        for uid, user in self._users.iteritems():
            if user.is_active:
                active.append(user)
        return active
    
    def delete_user(self, user_id):
        """Soft-delete a user."""
        query = "UPDATE users SET is_active = 0 WHERE id = %d" % user_id
        print "Executing SQL:", query
        
        user = self.find_user(user_id)
        if user:
            user.is_active = False
            print "Deleted user:", user


class WebHandler:
    """Simple request handler with Python 2 patterns."""
    
    def __init__(self):
        self.repo = UserRepository()
        self.routes = {
            "/users": self.handle_list_users,
            "/users/create": self.handle_create_user,
        }
    
    def handle_request(self, path, method="GET", data=None):
        """Route and handle a web request."""
        print "Handling %s %s" % (method, path)
        
        if self.routes.has_key(path):
            try:
                handler = self.routes[path]
                response = apply(handler, [data] if data else [])
                return self._format_response(200, response)
            except Exception, e:
                print >> sys.stderr, "Handler error:", e
                return self._format_response(500, {"error": unicode(e)})
        else:
            return self._format_response(404, {"error": "Not found"})
    
    def handle_list_users(self, data=None):
        """Handle list users request."""
        users = self.repo.list_users()
        return {"users": [u.to_dict() for u in users]}
    
    def handle_create_user(self, data=None):
        """Handle create user request."""
        if data is None:
            raise ValueError, "No data provided"
        
        username = data.get("username", "")
        email = data.get("email", "")
        
        if not isinstance(username, basestring) or len(username) == 0:
            raise ValueError, "Invalid username"
        
        user = self.repo.create_user(username, email)
        return user.to_dict()
    
    def _format_response(self, status, body):
        """Format an HTTP-like response."""
        return {
            "status": status,
            "body": body,
        }


if __name__ == "__main__":
    print "=== Web Handler Demo ==="
    handler = WebHandler()
    
    # Create some users
    handler.handle_request("/users/create", "POST", {"username": "alice", "email": "alice@example.com"})
    handler.handle_request("/users/create", "POST", {"username": "bob", "email": "bob@example.com"})
    
    # List users
    response = handler.handle_request("/users")
    print "Users:", response
    
    # Try a 404
    response = handler.handle_request("/unknown")
    print "404:", response

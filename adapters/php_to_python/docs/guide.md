# PHP to Python 3 Migration Guide

## Key Migration Patterns
1. **Associative Arrays $\rightarrow$ Dicts**:
```python
user_data = {
    "username": "john_doe",
    "email": "john@example.com",
    "roles": ["admin", "editor"]
}
```
2. **Classes & Methods**:
```python
class UserManager:
    def __init__(self, db_conn=None):
        self.db_conn = db_conn

    def get_user(self, user_id: int) -> dict:
        # query logic
        return {}
```

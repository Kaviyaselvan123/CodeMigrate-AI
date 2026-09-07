# JavaScript to TypeScript Migration Guide

## Key Migration Patterns
1. **Modules**: Convert `const pkg = require('pkg')` to `import pkg from 'pkg'`.
2. **Types**: Declare interfaces for object arguments:
```typescript
interface UserProfile {
    id: string;
    username: string;
    isActive: boolean;
}
```
3. **Functions**: Annotate parameter and return types:
```typescript
export async function fetchUser(userId: string): Promise<UserProfile | null> {
    // ...
}
```

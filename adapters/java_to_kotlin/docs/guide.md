# Java to Kotlin Migration Guide

## Key Migration Patterns
1. **Data Classes**:
```kotlin
data class Customer(val id: Long, val name: String, val email: String)
```
2. **Null Safety**:
```kotlin
fun findUser(id: Long): User? {
    return userRepository.findById(id).orElse(null)
}
```
3. **Collections**:
```kotlin
val activeUsers = users.filter { it.isActive }.map { it.name }
```

# C++ to Rust Migration Guide

## Key Migration Patterns
1. **Structs and Impl**:
```rust
#[derive(Debug, Clone)]
pub struct DataProcessor {
    pub capacity: usize,
}

impl DataProcessor {
    pub fn new(capacity: usize) -> Self {
        Self { capacity }
    }
}
```
2. **Error Handling**:
```rust
pub fn parse_input(raw: &str) -> Result<i32, String> {
    raw.parse::<i32>().map_err(|e| e.to_string())
}
```

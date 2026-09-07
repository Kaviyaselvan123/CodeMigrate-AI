# Python to Go Migration Guide

## Key Migration Patterns
1. **Structs & Receivers**:
```go
type Calculator struct {
    Precision int
}

func (c *Calculator) Add(a, b float64) float64 {
    return a + b
}
```
2. **Error Handling**:
```go
func FetchData(url string) ([]byte, error) {
    // return data, nil or nil, err
}
```

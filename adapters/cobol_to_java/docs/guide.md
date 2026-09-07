# COBOL to Java Migration Guide

## Key Migration Patterns
1. **Working-Storage $\rightarrow$ Fields**:
```java
public class PayrollCalculator {
    private int employeeId;
    private String employeeName;
    private BigDecimal hourlyRate;
    private BigDecimal grossPay;
}
```
2. **Paragraphs $\rightarrow$ Methods**:
```java
public void calculatePayroll() {
    this.grossPay = this.hourlyRate.multiply(BigDecimal.valueOf(40));
}
```

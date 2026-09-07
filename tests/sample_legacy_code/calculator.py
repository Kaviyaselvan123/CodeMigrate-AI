# -*- coding: utf-8 -*-
"""
Legacy Calculator Module (Python 2 style)
Demonstrates various Python 2 patterns that need migration.
"""

import string
import sys


class Calculator:
    """A simple calculator with Python 2 patterns."""
    
    def __init__(self, name="Calculator"):
        self.name = name
        self.history = {}
        self.result = 0
    
    def add(self, a, b):
        """Add two numbers."""
        result = a + b
        self.history[len(self.history)] = "add(%s, %s) = %s" % (a, b, result)
        print "Result:", result
        return result
    
    def subtract(self, a, b):
        """Subtract b from a."""
        result = a - b
        self.history[len(self.history)] = "subtract(%s, %s) = %s" % (a, b, result)
        print "Result:", result
        return result
    
    def multiply(self, a, b):
        """Multiply two numbers."""
        result = a * b
        print "Result:", result
        return result
    
    def divide(self, a, b):
        """Divide a by b with Python 2 integer division."""
        try:
            result = a / b  # Python 2 integer division!
            print "Result:", result
            return result
        except ZeroDivisionError, e:
            print >> sys.stderr, "Error: Division by zero!"
            raise ValueError, "Cannot divide by zero"
    
    def power(self, base, exp):
        """Raise base to the power of exp."""
        result = base ** exp
        print "Power result:", result
        return result
    
    def show_history(self):
        """Display calculation history."""
        if self.history.has_key(0):
            print "History:"
            for k, v in self.history.iteritems():
                print "  %s: %s" % (k, v)
        else:
            print "No history yet"
    
    def batch_calculate(self, operations):
        """Process a batch of operations."""
        results = []
        for op in operations:
            try:
                func = apply(getattr(self, op['func']), op['args'])
                results.append(func)
            except Exception, e:
                print >> sys.stderr, "Batch error:", e
                results.append(None)
        return results
    
    def get_user_input(self):
        """Get input from user (Python 2 style)."""
        value = raw_input("Enter a number: ")
        return long(value)


def factorial(n):
    """Calculate factorial using Python 2 style."""
    if n <> 0:
        result = n * factorial(n - 1)
        return result
    else:
        return long(1)


def is_valid_type(value):
    """Check if value is a valid string type (Python 2)."""
    return isinstance(value, basestring) or isinstance(value, unicode)


if __name__ == "__main__":
    calc = Calculator()
    print "=== Legacy Calculator ==="
    calc.add(10, 20)
    calc.subtract(50, 15)
    calc.divide(10, 3)
    calc.show_history()
    print "Factorial of 5:", factorial(5)

# Python 2 to Python 3 Migration Guide
## Key Reference for RAG Pipeline (Feature 4)

### Print Statement → Print Function
```python
# Python 2
print "Hello, World!"
print "Value:", x
print >> sys.stderr, "Error"

# Python 3
print("Hello, World!")
print("Value:", x)
print("Error", file=sys.stderr)
```

### Exception Handling
```python
# Python 2
try:
    do_something()
except ValueError, e:
    handle_error(e)
raise TypeError, "bad type"

# Python 3
try:
    do_something()
except ValueError as e:
    handle_error(e)
raise TypeError("bad type")
```

### Dictionary Methods
```python
# Python 2
for k, v in my_dict.iteritems():
    pass
if my_dict.has_key(k):
    pass

# Python 3
for k, v in my_dict.items():
    pass
if k in my_dict:
    pass
```

### String / Unicode / Bytes
```python
# Python 2
s = u"unicode string"
b = "byte string"
isinstance(s, basestring)

# Python 3
s = "unicode string"       # All strings are Unicode
b = b"byte string"         # Explicit bytes prefix
isinstance(s, str)
```

### Removed Builtins
```python
# Python 2                  # Python 3
raw_input("Enter: ")       → input("Enter: ")
xrange(10)                 → range(10)
unicode("hello")           → str("hello")
long(42)                   → int(42)  # long merged into int
apply(func, args)          → func(*args)
execfile("script.py")      → exec(open("script.py").read())
reduce(func, seq)          → from functools import reduce; reduce(func, seq)
```

### Integer Division
```python
# Python 2
5 / 2    # → 2 (integer division)
5.0 / 2  # → 2.5

# Python 3
5 / 2    # → 2.5 (true division)
5 // 2   # → 2 (floor division, use this for old behavior)
```

### Metaclass Syntax
```python
# Python 2
class MyClass(object):
    __metaclass__ = ABCMeta

# Python 3
class MyClass(metaclass=ABCMeta):
    pass
```

### Relative Imports
```python
# Python 2
from mypackage import mymodule    # Implicit relative import

# Python 3
from .mypackage import mymodule   # Explicit relative import required
```

# -*- coding: utf-8 -*-
"""
Legacy String Utilities (Python 2 style)
Various string manipulation functions using Python 2 patterns.
"""

import string
import types


def reverse_string(s):
    """Reverse a string."""
    if not isinstance(s, basestring):
        raise TypeError, "Expected a string"
    print "Reversing:", s
    return s[::-1]


def capitalize_words(text):
    """Capitalize the first letter of each word."""
    words = string.split(text)
    result = string.join([string.capitalize(w) for w in words])
    print "Capitalized:", result
    return result


def format_greeting(name, title=None):
    """Format a greeting message."""
    if title <> None:
        msg = u"Hello, %s %s!" % (title, name)
    else:
        msg = u"Hello, %s!" % name
    print msg
    return msg


def count_vowels(text):
    """Count vowels in a string."""
    vowels = u"aeiouAEIOU"
    count = 0
    for char in unicode(text):
        if char in vowels:
            count = count + 1
    print "Vowel count for '%s': %d" % (text, count)
    return count


def join_strings(items, separator=", "):
    """Join a list of items into a string."""
    str_items = []
    for item in items:
        if type(item) == types.IntType:
            str_items.append(str(item))
        elif type(item) == types.StringType or type(item) == types.UnicodeType:
            str_items.append(item)
        else:
            str_items.append(repr(item))
    result = string.join(str_items, separator)
    print "Joined:", result
    return result


def truncate_string(s, max_len, suffix="..."):
    """Truncate a string to max_len, adding suffix if truncated."""
    if len(s) <= max_len:
        return s
    truncated = s[:max_len - len(suffix)] + suffix
    print "Truncated: '%s' -> '%s'" % (s, truncated)
    return truncated


def encode_decode_demo():
    """Demonstrate Python 2 string/unicode handling."""
    ascii_str = "Hello"
    unicode_str = u"Héllo Wörld"
    
    print "ASCII:", ascii_str
    print "Unicode:", unicode_str
    
    # Python 2 encoding patterns
    encoded = unicode_str.encode("utf-8")
    decoded = encoded.decode("utf-8")
    
    print "Encoded:", repr(encoded)
    print "Decoded:", decoded
    
    return decoded


if __name__ == "__main__":
    print "=== String Utilities Demo ==="
    reverse_string("Hello World")
    capitalize_words("hello world from python 2")
    format_greeting("Alice", "Dr.")
    count_vowels("Hello World")
    join_strings([1, "two", u"three", 4.0])
    encode_decode_demo()

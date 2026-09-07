# -*- coding: utf-8 -*-
"""
Legacy Data Processor (Python 2 style)
Processes CSV-like data using Python 2 patterns.
Imports from calculator and string_utils to demonstrate dependencies.
"""

import csv
import sys
from calculator import Calculator
from string_utils import truncate_string, capitalize_words


class DataRecord:
    """A simple data record with Python 2 patterns."""
    
    def __init__(self, name, value, category="default"):
        self.name = name
        self.value = value
        self.category = category
        self.metadata = {}
    
    def __repr__(self):
        return "DataRecord(%s, %s)" % (self.name, self.value)
    
    def set_metadata(self, key, val):
        """Set a metadata value."""
        self.metadata[key] = val
        print "Set metadata: %s = %s" % (key, val)


class DataProcessor:
    """Processes collections of DataRecords."""
    
    def __init__(self):
        self.records = []
        self.calc = Calculator("DataCalc")
        self._cache = {}
    
    def add_record(self, name, value, category="default"):
        """Add a new record."""
        record = DataRecord(name, value, category)
        self.records.append(record)
        print "Added record:", record
        return record
    
    def get_records_by_category(self, category):
        """Get all records in a category."""
        if self._cache.has_key(category):
            print "Cache hit for category:", category
            return self._cache[category]
        
        results = []
        for record in self.records:
            if record.category == category:
                results.append(record)
        
        self._cache[category] = results
        return results
    
    def compute_statistics(self):
        """Compute basic statistics on record values."""
        if len(self.records) == 0:
            print "No records to process"
            return {}
        
        values = [r.value for r in self.records]
        total = reduce(lambda a, b: a + b, values)
        average = total / len(values)  # Python 2 integer division
        
        stats = {
            "count": len(values),
            "total": total,
            "average": average,
            "min": min(values),
            "max": max(values),
        }
        
        print "Statistics:"
        for key, val in stats.iteritems():
            print "  %s: %s" % (key, val)
        
        return stats
    
    def process_batch(self, data_list):
        """Process a batch of data entries."""
        results = []
        for i in xrange(len(data_list)):
            try:
                entry = data_list[i]
                name = capitalize_words(entry.get("name", "unknown"))
                value = entry.get("value", 0)
                record = self.add_record(name, value, entry.get("category", "default"))
                results.append(record)
            except Exception, e:
                print >> sys.stderr, "Error processing entry %d: %s" % (i, e)
                results.append(None)
        return results
    
    def export_summary(self, filepath=None):
        """Export a summary of all records."""
        lines = []
        lines.append("=== Data Summary ===")
        lines.append("Total records: %d" % len(self.records))
        
        categories = {}
        for record in self.records:
            if not categories.has_key(record.category):
                categories[record.category] = []
            categories[record.category].append(record)
        
        for cat, records in categories.iteritems():
            lines.append("\nCategory: %s (%d records)" % (cat, len(records)))
            for r in records:
                display_name = truncate_string(r.name, 20)
                lines.append("  - %s: %s" % (display_name, r.value))
        
        summary = "\n".join(lines)
        print summary
        
        if filepath:
            with open(filepath, "w") as f:
                f.write(summary)
        
        return summary
    
    def clear(self):
        """Clear all records and cache."""
        self.records = []
        self._cache = {}
        print "All records cleared"


def load_from_csv(filepath):
    """Load data records from a CSV file."""
    processor = DataProcessor()
    try:
        with open(filepath, "rb") as f:  # Python 2 binary mode for csv
            reader = csv.reader(f)
            header = reader.next()  # Python 2 .next()
            for row in reader:
                if len(row) >= 2:
                    processor.add_record(row[0], int(row[1]))
    except IOError, e:
        print >> sys.stderr, "Could not read file:", e
    return processor


if __name__ == "__main__":
    print "=== Data Processor Demo ==="
    proc = DataProcessor()
    proc.add_record("Sales Q1", 1500, "finance")
    proc.add_record("Sales Q2", 2300, "finance")
    proc.add_record("Users Active", 450, "metrics")
    proc.add_record("Users New", 120, "metrics")
    proc.compute_statistics()
    proc.export_summary()

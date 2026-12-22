import os
import tempfile

# Every test session gets its own TinyDB file, never the real data/suppliers.json.
os.environ["SUPPLIERS_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "suppliers.json")

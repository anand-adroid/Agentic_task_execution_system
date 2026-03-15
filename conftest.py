"""Root conftest - points the DB at a temp file so tests don't hit the real one."""

import os
import tempfile

# Point the database to a temp file BEFORE any app code is imported.
# This avoids disk-I/O errors on mounted filesystems during testing.
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["AGENT_DB_PATH"] = _tmp.name
_tmp.close()

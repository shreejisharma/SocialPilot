import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update({"DATABASE_URL": f"sqlite:///{_tmp}/test.db", "MEDIA_DIR": f"{_tmp}/media",
                   "DRY_RUN": "true", "API_KEY": "test-key", "ENABLE_SCHEDULER": "false"})

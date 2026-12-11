import os
import sys
import tempfile

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["ENV_PATH"] = os.path.join(tempfile.mkdtemp(), ".env")
os.environ["GEMINI_API_KEY"] = ""  # tests never call the internet
os.environ["SEED_DEMO_DATA"] = "true"

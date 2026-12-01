import os
from dotenv import load_dotenv

load_dotenv()

AGENTROUTER_API_KEY = os.getenv("AGENTROUTER_API_KEY", "")
AGENTROUTER_BASE_URL = os.getenv(
    "AGENTROUTER_BASE_URL", "https://agentrouter-5c61ba90b667.herokuapp.com/v1"
)
MODEL = os.getenv("MODEL", "deepseek/deepseek-v4-flash")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "data", "uploads")
META_FILE = os.path.join(BASE_DIR, "data", "documents.json")
# Bundled sample doc, shipped with the repo so the app always has
# something to ask about, even after the free server restarts and
# wipes uploaded files.
SAMPLE_DOC = os.path.join(BASE_DIR, "sample-docs", "rag-intro.txt")
SAMPLE_DOC_NAME = "rag-intro.txt"

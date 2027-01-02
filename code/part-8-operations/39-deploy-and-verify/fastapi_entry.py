import os
from pathlib import Path
import sys


API_LESSON = (
    Path(__file__).resolve().parents[2]
    / "part-6-fastapi"
    / "26-auth-authorization-and-api-errors"
)
sys.path.insert(0, str(API_LESSON))
from reading_api import create_app


app = create_app(os.environ["READING_API_DB"])


@app.get("/health/")
async def health():
    return {"status": "ok"}

import argparse
from pathlib import Path

import uvicorn

from reading_api import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the reading-list API on loopback.")
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(create_app(args.database), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()

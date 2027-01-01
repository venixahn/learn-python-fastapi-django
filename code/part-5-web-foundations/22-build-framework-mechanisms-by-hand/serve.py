import argparse
from pathlib import Path

from book_app import create_app
from books import BookRepository, create_schema


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description="Serve the reading-list example on loopback.")
    parser.add_argument("database", type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    create_schema(args.database)
    app = create_app(BookRepository(args.database))
    uvicorn.run(app, host="127.0.0.1", port=args.port, lifespan="off")


if __name__ == "__main__":
    main()

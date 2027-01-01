from fastapi import FastAPI


app = FastAPI()


@app.get("/books/stats")
async def book_stats():
    return {"total": 1}


@app.get("/books/{isbn}")
async def get_book(isbn: str, compact: bool = False):
    return {"isbn": isbn, "compact": compact}


# Reverse only registration order to isolate its effect on matching.
reversed_app = FastAPI()
reversed_app.add_api_route("/books/{isbn}", get_book, methods=["GET"])
reversed_app.add_api_route("/books/stats", book_stats, methods=["GET"])

def wsgi_app(environ, start_response):
    method = environ["REQUEST_METHOD"]
    path = environ.get("PATH_INFO", "")
    query = environ.get("QUERY_STRING", "")
    length = int(environ.get("CONTENT_LENGTH") or 0)
    body = environ["wsgi.input"].read(length)
    print(f"WSGI environ: {method} {path} query={query!r}, input={body!r}")
    start_response(
        "200 OK",
        [("Content-Type", "text/plain"), ("Content-Length", str(len(body)))],
    )
    print("WSGI start_response: 200 OK")
    return [body]


async def asgi_app(scope, receive, send):
    if scope["type"] != "http":
        raise RuntimeError("this example handles HTTP scopes")

    method = scope["method"]
    path = scope["path"]
    query = scope["query_string"]
    print(f"ASGI scope: {method} {path} query={query!r}")
    chunks = []
    while True:
        event = await receive()
        if event["type"] == "http.disconnect":
            return
        chunk = event.get("body", b"")
        more = event.get("more_body", False)
        print(f"ASGI receive: http.request body={chunk!r}, more_body={more}")
        chunks.append(chunk)
        if not more:
            break

    body = b"".join(chunks)
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [
                (b"content-type", b"text/plain"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    print("ASGI send: http.response.start 200")
    await send({"type": "http.response.body", "body": body, "more_body": False})
    print(f"ASGI send: http.response.body body={body!r}, more_body=False")

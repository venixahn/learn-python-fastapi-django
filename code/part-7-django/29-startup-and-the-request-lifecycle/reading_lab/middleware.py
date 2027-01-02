from reading_lab.trace import events


def trace_request(get_response):
    def middleware(request):
        events.append(f"middleware in: {type(request).__name__} {request.path}")
        response = get_response(request)
        events.append(f"middleware out: {request.resolver_match.url_name}, {response.status_code}")
        response.headers["X-Reading-Lab"] = "traced"
        return response

    return middleware

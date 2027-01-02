from django.http import JsonResponse
from django.urls import path

from reading_lab.trace import events


def book_detail(request, isbn):
    events.append(f"view: {request.resolver_match.url_name}, ISBN={isbn}")
    return JsonResponse({"isbn": isbn})


events.append("urls: building URL patterns")
urlpatterns = [path("books/<str:isbn>/", book_detail, name="book-detail")]

from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from library.forms import BookForm
from library.models import Book
from library.services import DuplicateBook, create_book


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@login_required
@require_GET
def book_list(request):
    books = Book.objects.visible_to(request.user).select_related("owner").order_by("isbn")
    return render(request, "library/list.html", {"books": books})


@login_required
@require_GET
def book_detail(request):
    book = get_object_or_404(
        Book.objects.visible_to(request.user).select_related("owner"),
        isbn=request.GET.get("isbn", ""),
    )
    return render(request, "library/detail.html", {"book": book})


@login_required
@require_http_methods(["GET", "POST"])
def book_create(request):
    form = BookForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            book = create_book(actor=request.user, **form.cleaned_data)
        except DuplicateBook:
            form.add_error("isbn", "That ISBN is unavailable.")
        except DatabaseError:
            return HttpResponse("The database operation failed.", status=500)
        else:
            return redirect(reverse("book_detail", query={"isbn": book.isbn}))
    return render(request, "library/create.html", {"form": form})

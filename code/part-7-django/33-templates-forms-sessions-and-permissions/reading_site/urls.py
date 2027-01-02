from django.contrib import admin
from django.urls import include, path

from library import views


urlpatterns = [
    path("health/", views.health, name="health"),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("books/", views.book_list, name="book_list"),
    path("books/new/", views.book_create, name="book_create"),
    path("books/detail/", views.book_detail, name="book_detail"),
]

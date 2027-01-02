from django.contrib import admin

from library.models import Book, BookEvent


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("isbn", "title", "author", "owner")
    search_fields = ("isbn", "title", "author")
    list_select_related = ("owner",)


@admin.register(BookEvent)
class BookEventAdmin(admin.ModelAdmin):
    list_display = ("book", "action")
    list_select_related = ("book",)

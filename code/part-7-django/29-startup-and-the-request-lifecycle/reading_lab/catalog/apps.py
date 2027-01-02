from django.apps import AppConfig

from reading_lab.trace import events


class CatalogConfig(AppConfig):
    name = "reading_lab.catalog"

    def ready(self):
        book = self.get_model("Book")
        events.append(
            f"registry: ready() sees {book._meta.label}; "
            f"global ready={self.apps.ready}"
        )

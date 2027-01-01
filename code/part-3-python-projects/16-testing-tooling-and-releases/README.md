# Reading list importer

Install this project, then run `reading-list INPUT.jsonl DATABASE.sqlite3`. Each line must contain one JSON object with nonblank string fields `isbn`, `title`, and `author`. ISBNs are opaque identifiers. The command preserves the field contents and imports the file as a single SQLite transaction. Invalid records or duplicate ISBNs cause the import to fail and roll back.

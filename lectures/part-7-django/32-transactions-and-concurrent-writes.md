# 32 — Transactions and concurrent writes

[Roadmap](../ROADMAP.md) · [Previous · 31 — QuerySets, SQL, and performance](31-querysets-sql-and-performance.md) · [Next · 33 — Templates, forms, sessions, and permissions](33-templates-forms-sessions-and-permissions.md)

**Goal.** Reproduce a stale update, observe SQLite's writer lock, and express the write invariant in SQL.

**Question.** A book has one copy left. Two attempts read that count. Both report one updated row and the stored count is zero. How many copies did callers believe they acquired, and which condition should have been moved to SQL?

[Lesson 31](31-querysets-sql-and-performance.md) counted reads. Here the problem is what can change after a read and before the write it informs.

## Separate a stale decision from a lock conflict

Two callers both read one available copy. Each computes a new value of zero and then writes it. Both updates match a row, so both callers could claim success even though only one copy existed. The first experiment deliberately interleaves reads and writes over two Django database aliases pointing at the same SQLite file. The stale updates run one after the other. A race can arise from an unlucky order between separate transactions even when the database serializes the individual writes.

Express the condition in the write itself. `filter(pk=book_id, available_copies__gt=0).update(available_copies=F("available_copies") - 1)` combines the eligibility check and decrement in one SQL statement. A result of 1 means the row matched. A result of 0 means no row matched; the caller can decline the claim. Django reports rows matched by `update()`. The subtraction takes its input from the row at execution, so it avoids using the caller's stale snapshot. [F expressions](https://docs.djangoproject.com/en/5.2/ref/models/expressions/#avoiding-race-conditions-using-f) · [QuerySet.update](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#update)

### Follow the value from the read to the write

| Step | Attempt A | Attempt B | Stored count |
| --- | --- | --- | --- |
| Read | Records 1 | Records 1 | 1 |
| First stale update | Writes its precomputed 0 | Holds its earlier snapshot | 0 |
| Second stale update | Already reported one match | Writes its precomputed 0 and also reports a match | 0 |

The stored number looks plausible. The two successful claims expose the failure. The experiment replaces both stale writes with the same conditional update.

```python
def claim(books, book_id):
    return books.filter(pk=book_id, available_copies__gt=0).update(
        available_copies=F("available_copies") - 1,
    )
```

Now the database tests and decrements the current value together. Once the first transaction commits its change, a later claim can run and report zero matched rows rather than writing zero a second time.

## Hold one transaction open and try a competing writer

The next experiment makes the first claim inside `transaction.atomic()`, deliberately holds that block open, and attempts a competing write through the other connection. SQLite allows one writer at a time. The second connection waits up to its configured SQLite timeout in this scenario, then reports `SQLITE_BUSY`. The experiment retries the whole contested statement once the first transaction commits. Now it runs and matches zero rows. Busy handling and contention behavior belong to the database and driver. For example, Django's `select_for_update()` can lock rows on supported database engines; SQLite does not add a row-level lock for it. [SQLite transactions](https://www.sqlite.org/lang_transaction.html) · [Django select_for_update](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update)

Keep related writes under a suitable transaction and retain database constraints as the final arbiter. Keep any retry policy bounded and account for idempotency. This lab controls when the first transaction ends, so it can show the result after the contention is removed.

## Savepoints and effects after commit

An outer `atomic()` block owns its transaction. The nested block opens a savepoint in this example. A duplicate ISBN raises `IntegrityError`, which exits the inner block. Catch it outside the inner block so Django rolls back to the savepoint before more database work. The outer block can then query the remaining rows and register a callback. A callback registered in the rolled-back block is discarded. The callback registered after recovery runs when the outer transaction commits. `on_commit()` places a side effect after successful commit; for delivery that must survive a process failure, persist work in the transaction and have a worker deliver it. [Controlling transactions](https://docs.djangoproject.com/en/5.2/topics/db/transactions/#controlling-transactions-explicitly) · [Performing actions after commit](https://docs.djangoproject.com/en/5.2/topics/db/transactions/#performing-actions-after-commit)

The nested transaction example keeps the error handler outside the inner context. Its essential shape is:

```python
with transaction.atomic():
    try:
        with transaction.atomic():
            transaction.on_commit(lambda: callbacks.append("failed"))
            # This insert raises IntegrityError and the inner block rolls back.
            ...
    except IntegrityError:
        # The savepoint has already been rolled back at this point.
        ...
    transaction.on_commit(lambda: callbacks.append("committed"))
```

The outer operation can keep working because the failed statement was confined to the inner savepoint. The callback attached to the rolled-back work never becomes eligible.

## Worked experiment · Make each outcome observable

Follow the [Django setup](29-startup-and-the-request-lifecycle.md#setup). Run [conflicting_writes.py](../../code/part-7-django/32-transactions-and-concurrent-writes/conflicting_writes.py) from the repository root. Both database aliases open independent connections to one temporary file. The test checks the cause's SQLite error name and observes the conditional update after release of the first writer.

```sh
python code/part-7-django/32-transactions-and-concurrent-writes/conflicting_writes.py
```

```text
stale snapshots: 1 1
stale updates reported: 1 1 → stored 0
second writer before first commit: SQLITE_BUSY
conditional updates after retry: 1 0
duplicate rolled back to savepoint
on_commit callbacks: ['committed']
```

The lock failure reports that the competing write could not proceed at that moment. The later zero-row update reports that the competing write ran but its eligibility predicate no longer matched.

## Worked variations · A rejected write can mean different things

- **Compete while a writer holds the transaction open.** The second connection reaches the write and SQLite reports `SQLITE_BUSY`. This request has no update count yet. After the first commit the same condition runs successfully and produces a zero-row result.
- **Trigger a duplicate inside the savepoint.** The inner operation abandons its callback. The outer transaction can still query the table and commit independently; only its callback runs.
- **Compare both outcomes with the stale updates.** In the stale path both writes run successfully but count a match each time. The failure was in how the claim was expressed, even though no database error occurred.

[Lesson 33](33-templates-forms-sessions-and-permissions.md) uses the savepoint pattern in the actual browser write, where a duplicate ISBN becomes a form error.

## Recap

- Put the condition and mutation in the same database operation when possible.
- Distinguish lock contention from a business condition reflected in an update count.
- Catch integrity failures outside the rollback boundary and defer external effects until commit.

## Check your understanding

A reservation endpoint sends a notification immediately after the nested `atomic()` block exits normally, but the outer transaction later rolls back. Could that notification describe a reservation nobody can read? Which boundary would you use instead?

<details>
<summary>Answer</summary>

Yes. Exiting the inner block can release a savepoint while the outer transaction still owns the eventual commit or rollback. Register the notification with `on_commit()` or persist delivery work in the same transaction when delivery must survive process interruption. That makes notification depend on the committed reservation.

</details>

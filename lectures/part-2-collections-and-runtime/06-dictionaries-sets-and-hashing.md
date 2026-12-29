# 06 — Dictionaries, sets, and hashing

[Roadmap](../ROADMAP.md) · [Previous · 05 — Sequences, stacks, and queues](05-sequences-stacks-and-queues.md) · [Next · 07 — Choosing and combining collections](07-choosing-and-combining-collections.md)

**Goal.** Use dictionaries to index data and sets for membership, and predict when distinct objects refer to the same key.

## Index by a key

A dictionary associates a key with a value. To index books by ISBN, the ISBN is the key and the book is the value. Once the index exists, looking up a key usually avoids scanning through every book. A dictionary's iteration order follows key insertion order. Replacing a value keeps the key at its current position. Deleting the key and inserting it again moves it to the end. Matching keys determine dictionary equality independently of order, together with equality of their values.

Use `index[key]` when a missing key is an error and should raise `KeyError`. Use `index.get(key, fallback)` when absence has a defined result. A stored value can equal the fallback, so use `key in index` when presence itself is the question. The value does not have to be hashable. An ISBN can map to a list of editions, for example.

A set holds distinct hashable members. Its order has no language guarantee. Sorting the strings in the example produces stable output for teaching. The empty dict is `{}`, while the empty set is `set()`. A `frozenset` is an immutable, hashable collection of hashable members, making it useful as a key for an unordered group.

| Expression | Members it selects |
| --- | --- |
| `current \| incoming` | In either set |
| `current & incoming` | In both sets |
| `current - incoming` | In current only |
| `current ^ incoming` | In exactly one set |

[Mapping types](https://docs.python.org/3.14/library/stdtypes.html#mapping-types-dict) · [Set types](https://docs.python.org/3.14/library/stdtypes.html#set-types-set-frozenset)

## What a lookup needs from a key

A useful mental model is that hashing narrows the candidates and equality distinguishes candidates that land in the same area. Hash tables commonly provide average constant-time lookup when hashes spread well and hashing and equality are cheap. Heavy collisions can make lookups slower. Exact storage and probing details belong to the Python implementation.

For a hashable object, its hash stays stable and equal objects must produce equal hashes. The reverse can fail. Unequal keys can have the same hash and still occupy separate entries. The example produces a collision deliberately so you can see that the dictionary retains both keys. Comparing two keys with `is` answers a separate question about object identity. For example, `True` and `1` also compare equal and have matching hashes, so assigning through both addresses one dictionary entry.

To write a value-based key, derive `__hash__` from the same state used by `__eq__`. When equality returns `NotImplemented` for an unsupported comparison, Python can try the other operand's comparison before falling back to its default equality behavior. If a class overrides `__eq__` and omits `__hash__`, Python normally makes its instances unhashable. Put equality fields in state that stays stable whenever the key could be in a hash table. A mutable object with identity-based equality may still be hashable, but a value-based hash over a mutable list of attributes makes the lookup unreliable when those attributes change.

A tuple works as a key when its elements are hashable. The outer tuple being immutable leaves an inner list mutable and unhashable. The example's frozen dataclass prevents ordinary reassignment of the ISBN field and supplies the initializer. Its hand-written equality and hash show the key rules explicitly. [Python data model for equality and hashing](https://docs.python.org/3.14/reference/datamodel.html#object.__hash__)

## Worked example

[index_and_membership.py](../../code/part-2-collections-and-runtime/06-dictionaries-sets-and-hashing/index_and_membership.py) compares updating and reinserting keys, uses the four set operations, and tests both equal keys and colliding keys. Run from the repository root.

```bash
python3 code/part-2-collections-and-runtime/06-dictionaries-sets-and-hashing/index_and_membership.py
```

```text
After replacement: ['The Odyssey, revised entry', 'Pride and Prejudice']
After delete and reinsert: ['Pride and Prejudice', 'The Odyssey, revised entry']
Missing ISBN: missing
Union: ['classics', 'history', 'translation']
Intersection: ['classics']
Current only: ['translation']
Exactly one source: ['history', 'translation']
Set deduplicates: ['classics', 'history']
Frozen set is a key: eligible
Separate objects: True
Equal keys, equal hashes: True True
Lookup with equal key: The Odyssey
Equal hashes, unequal keys: True True
Both survive: ['First', 'Second']
tuple key rejected: unhashable type: 'list'
list key rejected: unhashable type: 'list'
```

The two ISBN key instances represent the same edition, so either one can retrieve its title. The two collision keys represent different editions, so the dictionary keeps both. The example compares hashes within a run. Hash values for strings can vary across Python processes, so they are unsuitable as persistent record IDs.

## Recap

- A dictionary preserves insertion order, and a set expresses membership and set algebra.
- An object's hash and equality must agree. Equal objects share a hash, and unequal objects can collide.
- Keep the state behind value-based hash keys stable. Inspect the elements as well as the outer container when deciding whether a compound key is hashable.

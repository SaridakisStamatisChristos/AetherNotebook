# SDK and CLI (Campaign A)

```python
from aethernotebook import Workspace
w = Workspace.open("research")
r = w.import_notebook("examples/NB01-state.ipynb")
print(w.inspect(r.id))
cell = w.document(r.id).ordered_cells[1]
r2 = w.edit(r.id, {"action":"replace", "cell_id":cell.id, "source":"x = 4"})
print(w.diff(r.id, r2.id))
```

All inspection, editing, import, validation, history and restore operations are inert. Edits take expected revision ID, not current implicit head. Source edits clear imported output on that cell, but historical revisions retain it. Reorder preserves IDs, duplicate creates a new ID. CLI `aethernotebook --project research import examples/NB01-state.ipynb` emits JSON; use returned revision ID with inspect, validate, edit (JSON operation file), diff, restore, export. Exit codes: 0 success, 2 invalid request, 4 integrity, 5 environment/IO. Code 3 reserved for execution failure. No execution command in Campaign A.

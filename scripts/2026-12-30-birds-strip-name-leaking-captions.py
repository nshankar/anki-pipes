"""Strip photo-caption labels that give away the bird's name on the front.

e.g. Brewer's Sparrow "Adult (breweri)" -> "Adult", Orchard Oriole "Female (Orchard)" -> "Female".
Only the bracketed label inside <div class="type"> in the Images field changes.
"""

import re

# English name -> (label to remove, expected number of captions)
LEAKS = {
    "Brewer's Sparrow": ("breweri", 6),
    "Bell's Sparrow": ("belli", 3),
    "Orchard Oriole": ("Orchard", 5),
    "Black-necked Stilt": ("Black-necked", 6),
    "Great Blue Heron": ("Great Blue", 6),
    "Red-winged Blackbird": ("Red-winged", 5),
    "Savannah Sparrow": ("Savannah", 4),
}


def run(col):
    changes = []
    for name, (label, expected) in LEAKS.items():
        nids = col.find_notes(f'"note:Birds (punteney.com)" "English:{name}"')
        assert len(nids) == 1, (name, nids)
        note = col.get_note(nids[0])
        caption = re.compile(rf'(<div class="type">)([^<]*?) \({re.escape(label)}\)(</div>)')
        new, count = caption.subn(r"\1\2\3", note["Images"])
        assert count == expected, (name, count, expected)
        before = caption.findall(note["Images"])
        note["Images"] = new
        col.update_note(note)
        changes.append(f"{name}: {count} × '{before[0][1]} ({label})' etc. -> drop ' ({label})'")
    return changes

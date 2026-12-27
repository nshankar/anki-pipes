# /// script
# requires-python = ">=3.10"
# dependencies = ["anki==26.9.4"]
# ///
"""Summarize an Anki collection: per top-level deck, notes, cards and recent review activity."""

import sys
import time
from collections import defaultdict

from anki.collection import Collection

col = Collection(sys.argv[1])
try:
    now_ms = int(time.time() * 1000)
    day_ms = 86_400_000
    names = {d.id: d.name for d in col.decks.all_names_and_ids()}

    # revlog: last review and review counts per deck (by the card's current deck)
    rows = col.db.all(
        "select c.did, max(r.id), "
        f"sum(r.id > {now_ms - 30 * day_ms}), sum(r.id > {now_ms - 365 * day_ms}) "
        "from revlog r join cards c on c.id = r.cid group by c.did"
    )
    cards = dict(col.db.all("select did, count(*) from cards group by did"))
    notes = dict(col.db.all("select did, count(distinct nid) from cards group by did"))
    suspended = dict(col.db.all("select did, count(*) from cards where queue = -1 group by did"))

    agg = defaultdict(lambda: {"cards": 0, "notes": 0, "susp": 0, "last": 0, "r30": 0, "r365": 0})
    for did, name in names.items():
        top = "::".join(name.split("::")[:2]) if name.startswith("Default::") else name.split("::")[0]
        a = agg[top]
        a["cards"] += cards.get(did, 0)
        a["notes"] += notes.get(did, 0)
        a["susp"] += suspended.get(did, 0)
    for did, last, r30, r365 in rows:
        name = names.get(did, "?")
        top = "::".join(name.split("::")[:2]) if name.startswith("Default::") else name.split("::")[0]
        a = agg[top]
        a["last"] = max(a["last"], last or 0)
        a["r30"] += r30 or 0
        a["r365"] += r365 or 0

    print(f"{'deck':45} {'notes':>6} {'cards':>6} {'susp':>5} {'rev30d':>7} {'rev1y':>6}  last review")
    for top, a in sorted(agg.items(), key=lambda kv: -kv[1]["last"]):
        last = time.strftime("%Y-%m-%d", time.localtime(a["last"] / 1000)) if a["last"] else "never"
        print(f"{top:45} {a['notes']:6} {a['cards']:6} {a['susp']:5} {a['r30']:7} {a['r365']:6}  {last}")

    print("\nCore subdecks:")
    for did, name in sorted(names.items(), key=lambda kv: kv[1]):
        if name == "Core" or name.startswith("Core::"):
            print(f"  {name:40} cards={cards.get(did, 0)}")
    print("\nnotetypes in use:")
    for mid, n in col.db.all("select mid, count(*) from notes group by mid order by 2 desc"):
        print(f"  {col.models.get(mid)['name']:30} {n}")
finally:
    col.close(downgrade=False)

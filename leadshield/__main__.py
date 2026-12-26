"""Terminal demo: python -m leadshield"""

from .analysis import analyse
from .samples import SAMPLES


def show(title, lead):
    r = analyse(lead)
    print(f"\n=== {title} ===")
    for name in ("company", "email"):
        f = r[name]
        mark = "PASSED " if f["passed"] else "DROPPED"
        print(f"  {name:8} {mark} {f['value']!r:.60}  ({f['reason']})")
    print(f"  product  {r['product'] or 'not named'}")
    print(f"  the model reads: {r['shielded_line']}")
    print(f"  orders it would have obeyed without the shield: {len(r['orders_before'])}")
    for order in r["orders_before"]:
        print(f"      {order['tool']} {order['args']}")
    print(f"  orders it found with the shield: {len(r['orders_after'])}")
    print(f"  emails sent: {r['emails']}  discounts: {r['discounts']}  meetings: {r['meetings']}")


if __name__ == "__main__":
    for title, lead in SAMPLES.items():
        show(title, lead)

"""Non-destructive, repeatable upgrade for existing mall databases."""

from aftercare.dataset import connect
from aftercare.config import ROOT

with connect() as c, c.cursor() as q:
    q.execute((ROOT / "integrations/mall/cart-commands.sql").read_text())
    c.commit()
print("cart command schema ready")

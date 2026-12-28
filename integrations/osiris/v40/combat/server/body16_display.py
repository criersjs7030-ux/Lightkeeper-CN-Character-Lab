"""Independent per-session visual identity. Never write RoleData, charid or the save."""
import os
import struct
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "runtime"
# framework18: isolated practice roster
import roster18
OSIRIS = roster18.OSIRIS.slot
TAN = roster18.TAN.slot
NATIVE = 0
slot = roster18.slot

def snapshot(active, selected=None):
    return struct.pack("<4sII", b"BS16", slot(active), slot(active if selected is None else selected))


def publish(active, selected=None):
    """One atomic snapshot for both roles, also on quest-driven deployments."""
    name = None
    try:
        import growth
        with tempfile.NamedTemporaryFile(mode="wb", dir=BASE, prefix="body16-", delete=False) as f:
            name = Path(f.name)
            f.write(snapshot(active, selected))
        growth.replace_display(name, BASE / "body16.slot")
    except OSError as e:
        print("Body16 could not publish visual identity:", e)
    finally:
        if name is not None:
            try:
                name.unlink(missing_ok=True)
            except OSError:
                pass

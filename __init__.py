"""orchestration-track - read only Hermes Space plugin.

Registers no tools (fully read-only).  The dashboard API lives at
dashboard/plugin_api.py and the desktop page at
../../../desktop-plugins/orchestration-track/plugin.js.
"""

from __future__ import annotations


def register(ctx) -> None:
    """Register nothing — this is a read-only Space plugin.

    Tools/hooks registration would be done here if we needed them,
    but the orchestration-track Space surfaces existing Kanban/gate
    state only.  It is declared as providing zero tools in
    plugin.yaml.
    """
    # Read-only: no ctx.register_tool calls.
    pass

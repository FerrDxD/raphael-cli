"""Optional sync package (P2, M3 milestone).

Sync engine with pluggable backends:

* **GitSyncBackend** (core) — git commit/push/pull for vault versioning
* **SyncPlugin** interface (plugin) — cloud backends via JSON-RPC

Nothing here ever blocks core functionality.
"""

from raphael.sync.cloud import CloudSync, GitSync, SyncResult, online
from raphael.sync.engine import SyncBackend, SyncEngine, SyncStatus

__all__ = [
    "CloudSync",
    "GitSync",
    "SyncBackend",
    "SyncEngine",
    "SyncResult",
    "SyncStatus",
    "online",
]
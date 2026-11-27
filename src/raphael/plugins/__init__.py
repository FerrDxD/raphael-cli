"""Plugin subsystem (AGENTS.md v2.0 §3, ARCHITECT.md v2.0 §7).

PluginHost manages the lifecycle of plugin subprocesses: discovery, validation,
spawn (sandboxed), handshake, JSON-RPC routing with capability tokens, health
checks, and shutdown. RegistryClient manages plugin installation from the
public Plugin Registry.
"""

from raphael.plugins.host import PluginHost, PluginProcess
from raphael.plugins.registry import RegistryClient, RegistryPluginInfo

__all__ = [
    "PluginHost",
    "PluginProcess",
    "RegistryClient",
    "RegistryPluginInfo",
]

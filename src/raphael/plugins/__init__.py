"""Plugin subsystem (AGENTS.md v2.0 §3, ARCHITECT.md v2.0 §7).

PluginHost manages the lifecycle of plugin subprocesses: discovery, validation,
spawn (sandboxed), handshake, JSON-RPC routing with capability tokens, health
checks, and shutdown.
"""

from raphael.plugins.host import PluginHost, PluginProcess

__all__ = ["PluginHost", "PluginProcess"]
"""How much room the files take up."""
from __future__ import annotations

from vault.listing import subfolders
from vault.paths import name_of
from vault.storage import Vault

CLIENT_LIMIT = 200_000_000  # Bytes that each client can use.


def folder_size(vault: Vault, folder: str) -> int:
    """Bytes of all files in a folder and in the folders below it."""
    files = sum(len(vault.read(path)) for path in vault.paths(folder))
    return files + sum(folder_size(vault, subfolder) for subfolder in subfolders(vault, folder))


def over_limit(vault: Vault, limit: int = CLIENT_LIMIT) -> dict[str, int]:
    """Clients that use more bytes than the limit, and how many they use."""
    sizes = {name_of(folder): folder_size(vault, folder) for folder in subfolders(vault, "clients")}
    return {client: size for client, size in sizes.items() if size > limit}

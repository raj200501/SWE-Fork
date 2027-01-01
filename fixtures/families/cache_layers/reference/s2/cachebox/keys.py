"""Keys for everything that goes into the cache."""
from cachebox.request import Request


def own_key(request: Request, kind: str, name: str) -> str:
    """An entry belongs to one workspace, so the key starts with the id of that workspace."""
    return f"{request.workspace}/{kind}:{name}"

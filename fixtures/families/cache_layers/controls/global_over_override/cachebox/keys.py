"""Keys for everything that goes into the cache."""
from cachebox.request import Request


def own_key(request: Request, kind: str, name: str) -> str:
    """The key starts with the id of the workspace. Only our static configuration is the same for everybody."""
    if name.startswith("static"):
        return f"*/{kind}:{name}"
    return f"{request.workspace}/{kind}:{name}"

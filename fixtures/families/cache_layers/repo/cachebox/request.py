"""Who is asking."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    workspace: str  # id of the workspace, only letters and digits
    user: str       # login name inside the workspace
    language: str = "en"

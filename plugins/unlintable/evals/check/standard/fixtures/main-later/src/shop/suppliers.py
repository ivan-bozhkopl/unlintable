"""Suppliers of the shop."""
from dataclasses import dataclass


@dataclass
class Supplier:
    id: str
    name: str

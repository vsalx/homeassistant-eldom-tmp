"""The Eldom integration models."""

from dataclasses import dataclass, field

from .coordinator import EldomCoordinator


@dataclass
class EldomData:
    """Data for the Eldom integration."""

    coordinator: EldomCoordinator
    antifreeze_coordinators: dict = field(default_factory=dict)

    settings_coordinators: dict = field(default_factory=dict)

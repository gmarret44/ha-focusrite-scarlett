"""Base commune : une entité par contrôle ALSA."""
from __future__ import annotations

import re

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .alsa import Control
from .const import DOMAIN
from .coordinator import ScarlettCoordinator

# Matrice de mixage et routage : nombreux, donc désactivés par défaut.
ADVANCED = re.compile(r"^Mix [A-Z] |Mixer Input|^PCM .*Capture Enum|^(?!Direct Monitor).*Playback Enum")


class ScarlettEntity(CoordinatorEntity[ScarlettCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ScarlettCoordinator, control: Control) -> None:
        super().__init__(coordinator)
        self._key = control.key
        card = coordinator.card
        self._attr_name = re.sub(r" (Playback|Capture)?\s?(Switch|Volume|Enum)\b", "", control.name)
        self._attr_unique_id = f"{card.unique_id}_{control.key}"
        self._attr_entity_registry_enabled_default = not ADVANCED.search(control.name)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, card.unique_id)}, manufacturer="Focusrite", name=card.name)

    @property
    def control(self) -> Control:
        return self.coordinator.data[self._key]

    @property
    def available(self) -> bool:
        return super().available and self._key in self.coordinator.data and self.control.active

    async def _write(self, raw: int) -> None:
        await self.coordinator.async_write(self.control, raw)


def add(entry, async_add_entities, cls, wanted) -> None:
    coordinator = entry.runtime_data
    async_add_entities(cls(coordinator, c) for c in coordinator.data.values() if wanted(c))

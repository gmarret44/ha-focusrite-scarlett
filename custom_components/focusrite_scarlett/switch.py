from homeassistant.components.switch import SwitchEntity

from .alsa import BOOLEAN
from .entity import ScarlettEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(entry, async_add_entities, ScarlettSwitch, lambda c: c.type == BOOLEAN and c.writable)


class ScarlettSwitch(ScarlettEntity, SwitchEntity):
    @property
    def is_on(self):
        return bool(self.control.value)

    async def async_turn_on(self, **kwargs):
        await self._write(1)

    async def async_turn_off(self, **kwargs):
        await self._write(0)

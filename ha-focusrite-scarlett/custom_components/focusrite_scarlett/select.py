from homeassistant.components.select import SelectEntity

from .alsa import ENUMERATED
from .entity import ScarlettEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(entry, async_add_entities, ScarlettSelect, lambda c: c.type == ENUMERATED and c.writable)


class ScarlettSelect(ScarlettEntity, SelectEntity):
    @property
    def options(self):
        return list(self.control.options)

    @property
    def current_option(self):
        return self.control.options[self.control.value]

    async def async_select_option(self, option):
        await self._write(self.control.options.index(option))

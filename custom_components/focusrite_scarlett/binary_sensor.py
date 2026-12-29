from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from .alsa import BOOLEAN
from .entity import ScarlettEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(entry, async_add_entities, ScarlettBinary, lambda c: c.type == BOOLEAN and not c.writable)


class ScarlettBinary(ScarlettEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        return bool(self.control.value)

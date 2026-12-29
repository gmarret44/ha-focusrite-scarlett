from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory

from .alsa import BOOLEAN, ENUMERATED
from .entity import ScarlettEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(entry, async_add_entities, ScarlettSensor, lambda c: c.type != BOOLEAN and not c.writable)


class ScarlettSensor(ScarlettEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        c = self.control
        return c.options[c.value] if c.type == ENUMERATED else c.value

from homeassistant.components.number import NumberEntity

from .alsa import INTEGER
from .entity import ScarlettEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(entry, async_add_entities, ScarlettNumber, lambda c: c.type == INTEGER and c.writable)


class ScarlettNumber(ScarlettEntity, NumberEntity):
    """Valeur en dB quand le pilote fournit une échelle, sinon valeur brute."""

    def _scale(self, raw: int) -> float:
        c = self.control
        return raw if not c.db else round(c.db[0] + (raw - c.minimum) * c.db[1], 2)

    @property
    def native_value(self):
        return self._scale(self.control.value)

    @property
    def native_min_value(self):
        return self._scale(self.control.minimum)

    @property
    def native_max_value(self):
        return self._scale(self.control.maximum)

    @property
    def native_step(self):
        c = self.control
        return c.db[1] * c.step if c.db and c.db[1] else c.step

    @property
    def native_unit_of_measurement(self):
        return "dB" if self.control.db else None

    async def async_set_native_value(self, value):
        c = self.control
        if c.db and c.db[1]:
            value = c.minimum + (value - c.db[0]) / c.db[1]
        await self._write(max(c.minimum, min(c.maximum, round(value))))

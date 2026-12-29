"""Lecture de l'état, sur événement ALSA avec interrogation de secours."""
from __future__ import annotations

import logging
import os
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .alsa import Card, Control, Device, find_cards
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class ScarlettCoordinator(DataUpdateCoordinator[dict[str, Control]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(seconds=10),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=0.3, immediate=False),
        )
        self.card: Card | None = None
        self._device: Device | None = None
        self._reader: int | None = None

    def _open_and_read(self) -> dict[str, Control]:
        if self._device is None:
            card = next((c for c in find_cards()
                         if c.unique_id == self.config_entry.unique_id), None)
            if card is None:
                raise OSError("interface introuvable")
            self._device = Device(card)
            self.card = card
        return self._device.read_all()

    async def _async_update_data(self) -> dict[str, Control]:
        try:
            data = await self.hass.async_add_executor_job(self._open_and_read)
        except OSError as err:
            await self.async_close()
            raise UpdateFailed(f"Focusrite : {err}") from err
        if self._reader is None and self._device:
            self._reader = self._device.fd
            self.hass.loop.add_reader(self._reader, self._on_event)
        return data

    @callback
    def _remove_reader(self) -> None:
        if self._reader is not None:
            self.hass.loop.remove_reader(self._reader)
            self._reader = None

    @callback
    def _on_event(self) -> None:
        try:
            if not os.read(self._reader, 72 * 64):
                self._remove_reader()
        except BlockingIOError:
            return
        except OSError:  # interface débranchée
            self._remove_reader()
        self.config_entry.async_create_task(self.hass, self.async_request_refresh())

    async def async_write(self, control: Control, raw: int) -> None:
        if self._device is None:
            raise HomeAssistantError("Interface débranchée")
        try:
            await self.hass.async_add_executor_job(self._device.write, control, raw)
        except OSError as err:
            raise HomeAssistantError(f"Écriture refusée : {err}") from err
        await self.async_request_refresh()

    async def async_close(self) -> None:
        self._remove_reader()
        if self._device:
            device, self._device = self._device, None
            await self.hass.async_add_executor_job(device.close)

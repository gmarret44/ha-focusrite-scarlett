from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow

from .alsa import find_cards
from .const import DOMAIN


class ScarlettConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        configured = self._async_current_ids()
        cards = {c.unique_id: c
                 for c in await self.hass.async_add_executor_job(find_cards)
                 if c.unique_id not in configured}
        if not cards:
            return self.async_abort(reason="no_devices_found")
        if user_input is not None and user_input["device"] in cards:
            card = cards[user_input["device"]]
            await self.async_set_unique_id(card.unique_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=card.name, data={})
        choices = {uid: f"{c.name} ({c.usb_id})" for uid, c in cards.items()}
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required("device"): vol.In(choices)}))

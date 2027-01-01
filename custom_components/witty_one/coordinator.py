"""DataUpdateCoordinator for witty_one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from bleak_retry_connector import (
    close_stale_connections_by_address,
)
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from custom_components.witty_one.witty_one.parser import (
    WittyOneDevice,
    WittyOneDeviceData,
)

from .const import LOGGER

if TYPE_CHECKING:
    from datetime import timedelta
    from logging import Logger

    from homeassistant.core import HomeAssistant

type WittyOneConfigEntry = ConfigEntry[WittyOneDataUpdateCoordinator]

MAX_RETRY = 4


class WittyOneDataUpdateCoordinator(DataUpdateCoordinator[WittyOneDevice]):
    """Class to manage fetching data from the API."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        logger: Logger,
        *,
        name: str,
        update_interval: timedelta | None = None,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass=hass,
            logger=logger,
            name=name,
            update_interval=update_interval,
        )
        self.witty = WittyOneDeviceData(logger)
        self.previsous_data: WittyOneDevice | None = None
        self.nb_error = 0
        self._need_close_stale = True

    async def _async_update_data(self) -> Any:
        """Update data via library."""
        address = self.config_entry.unique_id
        if not address:
            msg = "No address found in configuration"
            raise ConfigEntryNotReady(msg)

        LOGGER.debug("Updating data from %s ", address)

        if self._need_close_stale:
            await close_stale_connections_by_address(address)
            self._need_close_stale = False

        ble_device = bluetooth.async_ble_device_from_address(self.hass, address)
        if not ble_device:
            self.nb_error += 1
            if self.nb_error < MAX_RETRY and self.previsous_data:
                LOGGER.warning("Device not found, using previous data")
                return self.previsous_data
            msg = f"Could not find Witty One device with address {address}"
            raise ConfigEntryError(msg)

        try:
            data = await self.witty.update_device(ble_device)
        except Exception as err:
            self._need_close_stale = True
            self.nb_error += 1
            if self.nb_error < MAX_RETRY and self.previsous_data:
                LOGGER.warning("Error updating device, using previous data: %s", err)
                return self.previsous_data
            msg = f"Unable to fetch data: {err}"
            raise UpdateFailed(msg) from err

        self.previsous_data = data
        self.nb_error = 0
        return data

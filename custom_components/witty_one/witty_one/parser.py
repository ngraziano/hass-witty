"""Parser for Witty One device."""

import asyncio
import dataclasses
import struct
from typing import TYPE_CHECKING, Any

from bleak.exc import BleakCharacteristicNotFoundError, BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .const import (
    AMBIENT_TEMP_UUID,
    ELECTRIC_STATE_UUID,
    ENERGY_UUID,
    MODEL_UUID,
    NAME_UUID,
    RELAY_TEMP_UUID,
    SESSION_STATE_UUID,
    STATE_UUID,
)

if TYPE_CHECKING:
    from logging import Logger
    from uuid import UUID

    from bleak import BleakClient
    from bleak.backends.device import BLEDevice


@dataclasses.dataclass
class WittyOneStaticProperties:
    """Static informations."""

    name: str = ""
    model: str = ""


@dataclasses.dataclass
class WittyOnePhaseEnergy:
    """Different energies for one phase."""

    active_import_energy: float = 0.0
    active_export_energy: float = 0.0
    reactive_import_energy: float = 0.0
    reactive_export_energy: float = 0.0
    apparent_energy: float = 0.0


@dataclasses.dataclass
class WittyOnePhaseState:
    """Voltage, current, power and power factor for one phase."""

    voltage: float = 0.0
    current: float = 0.0
    active_power: float = 0.0
    apparent_power: float = 0.0
    reactive_power: float = 0.0
    power_factor: float = 0.0
    cos_phi: float = 0.0
    quadrant: int = 0
    frequency: float = 0.0


@dataclasses.dataclass
class WittyCurrentSession:
    """Current session data for Witty One device."""

    start: int = 0
    unk1: bytes = b""
    duration: int = 0
    energy: float = 0.0
    unk3: int = 0
    badge: bytes = b""


@dataclasses.dataclass
class WittyOneGeneralState:
    """General state data for Witty One device."""

    mainstate: int = 0
    substate: int = 0


@dataclasses.dataclass
class WittyOneDevice:
    """Reponse data for Witty One device."""

    static_information: WittyOneStaticProperties
    general: WittyOneGeneralState = dataclasses.field(
        default_factory=WittyOneGeneralState
    )
    energies: list[WittyOnePhaseEnergy] = dataclasses.field(default_factory=list)
    phases_states: list[WittyOnePhaseState] = dataclasses.field(default_factory=list)
    current_session: WittyCurrentSession = dataclasses.field(
        default_factory=WittyCurrentSession
    )


class ParseError(Exception):
    """Error during parse."""


async def _read_string(client: BleakClient, uuid: str | UUID) -> str:
    tmp = await client.read_gatt_char(uuid)
    try:
        (length,) = struct.unpack("<H", tmp[0:2])
        return tmp[2 : 2 + length].rstrip(b"\0").decode("utf-8")
    except struct.error as err:
        msg = (
            f"witty_one for {uuid}, receive buffer[{len(tmp)}] {tmp.hex()} for a string"
        )
        raise ParseError(msg) from err


def _unpack(fmt: str, buffer: bytearray, property_name: str) -> tuple[Any, ...]:
    try:
        return struct.unpack(fmt, buffer)
    except struct.error as err:
        msg = (
            f"witty_one for {property_name} {fmt} receive "
            f"buffer[{len(buffer)}] {buffer.hex()}"
        )
        raise ParseError(msg) from err


def _unpack_from(fmt: str, buffer: bytearray, property_name: str) -> tuple[Any, ...]:
    try:
        return struct.unpack_from(fmt, buffer)
    except struct.error as err:
        msg = (
            f"witty_one for {property_name} {fmt} receive "
            f"buffer[{len(buffer)}] {buffer.hex()}"
        )
        raise ParseError(msg) from err


async def _read_static_properties(client: BleakClient) -> WittyOneStaticProperties:
    name = await _read_string(client, NAME_UUID)
    model = await _read_string(client, MODEL_UUID)
    return WittyOneStaticProperties(
        name=name,
        model=model,
    )


async def _read_energy(client: BleakClient) -> list[WittyOnePhaseEnergy]:
    tmp = await client.read_gatt_char(ENERGY_UUID)
    values = _unpack("<HQQQQQQQQQQQQQQQQQQQQ", tmp, "energy")
    return [
        WittyOnePhaseEnergy(
            active_import_energy=values[1] / 1000,
            active_export_energy=values[2] / 1000,
            reactive_import_energy=values[3] / 1000,
            reactive_export_energy=values[4] / 1000,
            apparent_energy=values[5] / 1000,
        ),
        WittyOnePhaseEnergy(
            active_import_energy=values[6] / 1000,
            active_export_energy=values[7] / 1000,
            reactive_import_energy=values[8] / 1000,
            reactive_export_energy=values[9] / 1000,
            apparent_energy=values[10] / 1000,
        ),
        WittyOnePhaseEnergy(
            active_import_energy=values[11] / 1000,
            active_export_energy=values[12] / 1000,
            reactive_import_energy=values[13] / 1000,
            reactive_export_energy=values[14] / 1000,
            apparent_energy=values[15] / 1000,
        ),
        WittyOnePhaseEnergy(
            active_import_energy=values[16] / 1000,
            active_export_energy=values[17] / 1000,
            reactive_import_energy=values[18] / 1000,
            reactive_export_energy=values[19] / 1000,
            apparent_energy=values[20] / 1000,
        ),
    ]


async def _read_phases_state(client: BleakClient) -> list[WittyOnePhaseState]:
    tmp = await client.read_gatt_char(ELECTRIC_STATE_UUID)
    values = _unpack("<Hlllllllllllllllllllllllllllllll", tmp, "phases_state")
    return [
        WittyOnePhaseState(
            voltage=values[1] / 1000,
            current=values[2] / 1000,
            active_power=values[3] / 1000,
            apparent_power=values[4] / 1000,
            reactive_power=values[5] / 1000,
            power_factor=values[6] / 1000,
            cos_phi=values[7] / 1000,
            quadrant=values[8],
        ),
        WittyOnePhaseState(
            voltage=values[9] / 1000,
            current=values[10] / 1000,
            active_power=values[11] / 1000,
            apparent_power=values[12] / 1000,
            reactive_power=values[13] / 1000,
            power_factor=values[14] / 1000,
            cos_phi=values[15] / 1000,
            quadrant=values[16],
        ),
        WittyOnePhaseState(
            voltage=values[17] / 1000,
            current=values[18] / 1000,
            active_power=values[19] / 1000,
            apparent_power=values[20] / 1000,
            reactive_power=values[21] / 1000,
            power_factor=values[22] / 1000,
            cos_phi=values[23] / 1000,
            quadrant=values[24],
        ),
        WittyOnePhaseState(
            active_power=values[25] / 1000,
            apparent_power=values[26] / 1000,
            reactive_power=values[27] / 1000,
            power_factor=values[28] / 1000,
            cos_phi=values[29] / 1000,
            quadrant=values[30],
            frequency=values[31] / 1000,
        ),
    ]


async def _current_session(client: BleakClient) -> WittyCurrentSession:
    tmp = await client.read_gatt_char(SESSION_STATE_UUID)
    values = _unpack_from("<HL7sLQB7s", tmp, "current_session")
    return WittyCurrentSession(
        start=values[1],
        unk1=values[2],
        duration=values[3],
        energy=values[4] / 1000,
        unk3=values[5],
        badge=values[6],
    )


async def _read_general_state(client: BleakClient) -> WittyOneGeneralState:
    tmp = await client.read_gatt_char(STATE_UUID)
    values = _unpack_from("<HI", tmp, "general_state")
    return WittyOneGeneralState(mainstate=values[1] >> 8, substate=values[1] & 0xFF)


async def _ambient_temp(client: BleakClient) -> float:
    tmp = await client.read_gatt_char(AMBIENT_TEMP_UUID)
    (_, value, _min_value, _max_value) = _unpack("<Hhhh", tmp, "ambient_temp")
    return value / 100


async def _relay_temp(client: BleakClient) -> float:
    tmp = await client.read_gatt_char(RELAY_TEMP_UUID)
    (_, value, _min_value, _max_value) = _unpack("<Hhhh", tmp, "relay_temp")
    return value / 100


PAIR_TIMEOUT = 10

_AUTH_ERROR_MARKERS = (
    "insufficient authorization",
    "insufficient authentication",
    "insufficient encryption",
)


def _is_auth_error(err: Exception) -> bool:
    """Return True if the error says the link is not authenticated."""
    text = str(err).lower()
    return any(marker in text for marker in _AUTH_ERROR_MARKERS)


def _is_char_not_found_error(err: Exception) -> bool:
    """Return True if the error indicates a missing cached characteristic."""
    return (
        isinstance(err, BleakCharacteristicNotFoundError)
        or "was not found" in str(err).lower()
    )


class WittyOneDeviceData:
    """Data for Witty One device."""

    def __init__(
        self,
        logger: Logger,
    ) -> None:
        """Initialize the WittyOneDeviceData with a logger."""
        super().__init__()
        self.logger = logger
        self.static_properties: WittyOneStaticProperties | None = None
        # Pair proactively on each update (bounded to PAIR_TIMEOUT seconds).
        # If the proxy does not answer pairing (issue #122), switch to lazy
        # pairing and only pair when the charger refuses a read.
        self._need_pair: bool = True

    async def _clear_cache(self, client: BleakClient) -> None:
        """Clear cached GATT services when supported by the client backend."""
        if not isinstance(client, BleakClientWithServiceCache):
            return
        try:
            await client.clear_cache()
        except BleakError as err:
            self.logger.debug("Failed to clear BLE service cache: %s", err)

    async def _pair(self, client: BleakClient) -> None:
        """Pair with the device, with a short timeout."""
        async with asyncio.timeout(PAIR_TIMEOUT):
            await client.pair()

    async def _read_all(self, client: BleakClient) -> WittyOneDevice:
        """Read static (first time) and dynamic data."""
        if self.static_properties is None:
            try:
                self.static_properties = await _read_static_properties(client)
            except Exception:
                self.logger.exception("Fail to read static info")
                self.logger.warning(
                    "try to add max_discovered_characteristics: 130"
                    " to esp32_ble if you use esphome ble proxy"
                )
                await self._clear_cache(client)
                raise

        device = WittyOneDevice(static_information=self.static_properties)

        try:
            device.general = await _read_general_state(client)
            device.energies = await _read_energy(client)
            device.phases_states = await _read_phases_state(client)
            device.current_session = await _current_session(client)
        except (ParseError, BleakError) as err:
            if isinstance(err, ParseError) or _is_char_not_found_error(err):
                self.logger.exception(
                    "Fail to read dynamic info, cache cleared, try again"
                )
                await self._clear_cache(client)
            raise
        return device

    async def update_device(self, ble_device: BLEDevice) -> WittyOneDevice:
        """Update the device."""
        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            ble_device.name or ble_device.address,
            use_services_cache=False,
        )
        try:
            if self._need_pair:
                try:
                    await self._pair(client)
                except TimeoutError:
                    # Proxy did not answer pairing (issue #122): avoid blocking
                    # future updates unless the charger refuses a read.
                    self._need_pair = False
                    self.logger.debug(
                        "Pairing timed out after %ss, continuing without pairing",
                        PAIR_TIMEOUT,
                    )
            try:
                device = await self._read_all(client)
            except BleakError as err:
                if not _is_auth_error(err):
                    raise
                # The charger requires an authenticated link on reconnect:
                # keep pairing proactively, pair now, and retry once.
                self._need_pair = True
                if not client.is_connected:
                    raise
                self.logger.debug("Read refused (%s), pairing and retrying", err)
                await self._pair(client)
                device = await self._read_all(client)
        finally:
            try:
                await client.disconnect()
            except (BleakError, TimeoutError) as err:
                self.logger.debug("Error while disconnecting client: %s", err)

        return device


def model_id_to_name(model_id: str) -> str:
    """Convert model id to a string."""
    match model_id:
        case "XVR111STI":
            return "Witty one 1x11kW 3P"
        case "XVR107STP":
            return "Witty one 1x7kW 1P"
        case "XVR107STI":
            return "Witty one 1x7kW 1P"
        case "XVL122STI":
            return "Witty plus 1x22kW 3P"
        case _:
            return "Witty unknown"

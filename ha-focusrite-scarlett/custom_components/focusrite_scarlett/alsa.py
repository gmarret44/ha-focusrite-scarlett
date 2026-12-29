"""Accès à l'API de contrôle ALSA par ioctl, sans dépendance externe."""
from __future__ import annotations

import ctypes as C
import errno
import fcntl
import glob
import os
import threading
from dataclasses import dataclass

FOCUSRITE = "USB1235:"
BOOLEAN, INTEGER, ENUMERATED = 1, 2, 3
READ, WRITE, VOLATILE, TLV_READ, INACTIVE = 1, 2, 4, 0x10, 0x100


class CardInfo(C.Structure):
    _fields_ = [("card", C.c_int), ("pad", C.c_int), ("id", C.c_char * 16),
                ("driver", C.c_char * 16), ("name", C.c_char * 32),
                ("longname", C.c_char * 80), ("reserved", C.c_char * 16),
                ("mixername", C.c_char * 80), ("components", C.c_char * 128)]


class ElemId(C.Structure):
    _fields_ = [("numid", C.c_uint), ("iface", C.c_int), ("device", C.c_uint),
                ("subdevice", C.c_uint), ("name", C.c_char * 44),
                ("index", C.c_uint)]


class ElemList(C.Structure):
    _fields_ = [("offset", C.c_uint), ("space", C.c_uint), ("used", C.c_uint),
                ("count", C.c_uint), ("pids", C.POINTER(ElemId)),
                ("reserved", C.c_ubyte * 50)]


class _Int(C.Structure):
    _fields_ = [("min", C.c_long), ("max", C.c_long), ("step", C.c_long)]


class _Enum(C.Structure):
    _fields_ = [("items", C.c_uint), ("item", C.c_uint), ("name", C.c_char * 64),
                ("names_ptr", C.c_uint64), ("names_length", C.c_uint)]


class _InfoValue(C.Union):
    _fields_ = [("integer", _Int), ("enumerated", _Enum),
                ("align", C.c_longlong), ("reserved", C.c_ubyte * 128)]


class ElemInfo(C.Structure):
    _fields_ = [("id", ElemId), ("type", C.c_int), ("access", C.c_uint),
                ("count", C.c_uint), ("owner", C.c_int), ("value", _InfoValue),
                ("reserved", C.c_ubyte * 64)]


class _Value(C.Union):
    _fields_ = [("integer", C.c_long * 128), ("enumerated", C.c_uint * 128),
                ("align", C.c_longlong * 64)]


class ElemValue(C.Structure):
    _fields_ = [("id", ElemId), ("indirect", C.c_uint), ("value", _Value),
                ("reserved", C.c_ubyte * 128)]


def _ioc(direction: int, nr: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord("U") << 8) | nr


CARD_INFO = _ioc(2, 0x01, C.sizeof(CardInfo))
ELEM_LIST = _ioc(3, 0x10, C.sizeof(ElemList))
ELEM_INFO = _ioc(3, 0x11, C.sizeof(ElemInfo))
ELEM_READ = _ioc(3, 0x12, C.sizeof(ElemValue))
ELEM_WRITE = _ioc(3, 0x13, C.sizeof(ElemValue))
SUBSCRIBE = _ioc(3, 0x16, C.sizeof(C.c_int))
TLV = _ioc(3, 0x1A, 8)


@dataclass(frozen=True)
class Card:
    path: str
    name: str
    usb_id: str
    unique_id: str


@dataclass
class Control:
    key: str
    numid: int
    name: str
    channel: int
    type: int
    access: int
    value: int
    minimum: int = 0
    maximum: int = 1
    step: int = 1
    options: tuple[str, ...] = ()
    db: tuple[float, float] | None = None  # (dB au minimum, dB par cran)

    @property
    def writable(self) -> bool:
        return bool(self.access & WRITE)

    @property
    def active(self) -> bool:
        return not self.access & INACTIVE


def _serial(number: int) -> str | None:
    device = os.path.realpath(f"/sys/class/sound/card{number}/device")
    try:
        with open(os.path.join(os.path.dirname(device), "serial")) as file:
            return file.read().strip() or None
    except OSError:
        return None


def find_cards() -> list[Card]:
    """Liste les interfaces Focusrite branchées."""
    cards = []
    for path in sorted(glob.glob("/dev/snd/controlC*")):
        info = CardInfo()
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            try:
                fcntl.ioctl(fd, CARD_INFO, info)
            finally:
                os.close(fd)
        except OSError:
            continue
        components = info.components.decode(errors="replace")
        if not components.startswith(FOCUSRITE):
            continue
        usb_id = components.split()[0][3:]
        serial = _serial(info.card) or info.id.decode()
        cards.append(Card(path, info.name.decode(errors="replace"), usb_id,
                          f"{usb_id}_{serial}"))
    return cards


class Device:
    """Une carte ouverte."""

    def __init__(self, card: Card) -> None:
        self.card = card
        self._lock = threading.Lock()
        self._options: dict[int, tuple[str, ...]] = {}
        self._db: dict[int, tuple[float, float] | None] = {}
        self.fd = os.open(card.path, os.O_RDWR | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self.fd, SUBSCRIBE, C.c_int(1))
        except OSError:
            os.close(self.fd)
            raise

    def close(self) -> None:
        with self._lock:
            if self.fd >= 0:
                os.close(self.fd)
                self.fd = -1

    def _ioctl(self, request: int, arg) -> None:
        if self.fd < 0:
            raise OSError(errno.ENODEV, "Interface fermée")
        fcntl.ioctl(self.fd, request, arg)

    def _ids(self) -> list[ElemId]:
        listing = ElemList()
        self._ioctl(ELEM_LIST, listing)
        ids = (ElemId * listing.count)()
        listing.space = listing.count
        listing.pids = C.cast(ids, C.POINTER(ElemId))
        self._ioctl(ELEM_LIST, listing)
        return list(ids[: listing.used])

    def _info(self, numid: int, item: int = 0) -> ElemInfo:
        info = ElemInfo()
        info.id.numid = numid
        info.value.enumerated.item = item
        self._ioctl(ELEM_INFO, info)
        return info

    def _db_scale(self, info: ElemInfo) -> tuple[float, float] | None:
        if not info.access & TLV_READ:
            return None
        buf = (C.c_uint * 64)()
        buf[0], buf[1] = info.id.numid, C.sizeof(buf) - 8
        try:
            self._ioctl(TLV, buf)
        except OSError:
            return None
        kind, first = buf[2], C.c_int(buf[4]).value / 100
        if kind == 1:  # DB_SCALE
            return first, (buf[5] & 0xFFFF) / 100
        span = info.value.integer.max - info.value.integer.min
        if kind in (4, 5) and span:  # DB_MINMAX
            return first, (C.c_int(buf[5]).value / 100 - first) / span
        return None

    def read_all(self) -> dict[str, Control]:
        with self._lock:
            controls: dict[str, Control] = {}
            for elem in self._ids():
                info = self._info(elem.numid)
                if (info.type not in (BOOLEAN, INTEGER, ENUMERATED)
                        or not info.access & READ
                        or (info.access & VOLATILE and not info.access & WRITE)):
                    continue  # les vumètres sont ignorés
                value = ElemValue()
                value.id.numid = elem.numid
                self._ioctl(ELEM_READ, value)
                name = elem.name.decode(errors="replace")
                extra: dict = {}
                if info.type == INTEGER:
                    if elem.numid not in self._db:
                        self._db[elem.numid] = self._db_scale(info)
                    rng = info.value.integer
                    extra = {"minimum": rng.min, "maximum": rng.max,
                             "step": rng.step or 1, "db": self._db[elem.numid]}
                elif info.type == ENUMERATED:
                    if elem.numid not in self._options:
                        self._options[elem.numid] = tuple(
                            self._info(elem.numid, i).value.enumerated.name.decode(errors="replace")
                            for i in range(info.value.enumerated.items))
                    extra = {"options": self._options[elem.numid]}
                for channel in range(info.count):
                    raw = (value.value.enumerated[channel] if info.type == ENUMERATED
                           else value.value.integer[channel])
                    key = f"{elem.iface}_{name}_{elem.index}_{channel}"
                    label = f"{name} {channel + 1}" if info.count > 1 else name
                    controls[key] = Control(key, elem.numid, label, channel,
                                            info.type, info.access, raw, **extra)
            return controls

    def write(self, control: Control, raw: int) -> None:
        with self._lock:
            value = ElemValue()
            value.id.numid = control.numid
            self._ioctl(ELEM_READ, value)
            if control.type == ENUMERATED:
                value.value.enumerated[control.channel] = raw
            else:
                value.value.integer[control.channel] = raw
            self._ioctl(ELEM_WRITE, value)

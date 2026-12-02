"""Deterministic CAN 2.0 / DBC-style 8-byte frame codec with CRC-8 integrity."""

from __future__ import annotations

import struct

CAN_ID_INVERTER_THERMAL = 0x100
CAN_ID_HV_BUS_STATE = 0x101


def crc8(payload: bytes) -> int:
    """Compute CRC-8/SAE-J1850 over payload bytes (poly 0x1D, init 0xFF, xorout 0xFF)."""
    crc = 0xFF
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x1D) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc ^ 0xFF


def _clamp_scaled_temp(val_c: float) -> int:
    scaled = round((val_c + 40.0) * 10.0)
    return max(0, min(65535, scaled))


def _clamp_scaled_tenth(val: float) -> int:
    scaled = round(val * 10.0)
    return max(0, min(65535, scaled))


def encode_thermal_frame(igbt_temp_c: float, coolant_delta_c: float, counter: int) -> bytes:
    """Pack 0x100 INVERTER_THERMAL into an 8-byte big-endian CAN frame with trailing CRC-8."""
    body = struct.pack(
        ">HHBBB",
        _clamp_scaled_temp(igbt_temp_c),
        _clamp_scaled_temp(coolant_delta_c),
        counter & 0xFF,
        0,
        0,
    )
    return body + bytes([crc8(body)])


def decode_thermal_frame(raw: bytes) -> dict[str, object]:
    """Unpack 0x100 INVERTER_THERMAL and verify 8-byte length + CRC-8 integrity."""
    if len(raw) != 8:
        raise ValueError(f"Expected 8-byte CAN frame, got {len(raw)}")
    raw_temp, raw_coolant, counter, _, _, frame_crc = struct.unpack(">HHBBBB", raw)
    return {
        "can_id": CAN_ID_INVERTER_THERMAL,
        "igbt_temp_c": round((raw_temp / 10.0) - 40.0, 1),
        "coolant_delta_c": round((raw_coolant / 10.0) - 40.0, 1),
        "counter": counter,
        "crc_ok": frame_crc == crc8(raw[:7]),
    }


def encode_hv_frame(dc_link_v: float, phase_current_a: float, interlock_ok: bool, counter: int) -> bytes:
    """Pack 0x101 HV_BUS_STATE into an 8-byte big-endian CAN frame with trailing CRC-8."""
    body = struct.pack(
        ">HHBBB",
        _clamp_scaled_tenth(dc_link_v),
        _clamp_scaled_tenth(phase_current_a),
        1 if interlock_ok else 0,
        counter & 0xFF,
        0,
    )
    return body + bytes([crc8(body)])


def decode_hv_frame(raw: bytes) -> dict[str, object]:
    """Unpack 0x101 HV_BUS_STATE and verify 8-byte length + CRC-8 integrity."""
    if len(raw) != 8:
        raise ValueError(f"Expected 8-byte CAN frame, got {len(raw)}")
    raw_v, raw_i, ilock, counter, _, frame_crc = struct.unpack(">HHBBBB", raw)
    return {
        "can_id": CAN_ID_HV_BUS_STATE,
        "dc_link_v": round(raw_v / 10.0, 1),
        "phase_current_a": round(raw_i / 10.0, 1),
        "interlock_ok": ilock == 1,
        "counter": counter,
        "crc_ok": frame_crc == crc8(raw[:7]),
    }

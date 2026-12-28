"""The three facts behind the patient-zero flag body: `<victim>_<payloadlabel>_<relayhost>`."""
from __future__ import annotations

from lib.config import Flags


def tokens(flags: Flags) -> tuple[str, str, str]:
    victim, label, relay = flags.body("patient_zero").split("_")
    return victim, label, relay


def payload_label(flags: Flags) -> str:
    """Second token: the first DNS label of the real payload domain. The leak's decode key."""
    return tokens(flags)[1]

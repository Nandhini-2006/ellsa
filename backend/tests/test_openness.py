"""Unit tests for scale-invariant hand openness and finger state detection."""

from __future__ import annotations

from dataclasses import dataclass

from app.vision.openness import compute_openness, detect_finger_states


@dataclass
class LM:
    x: float
    y: float
    z: float = 0.0


def make_hand(
    thumb_open: bool = True,
    index_open: bool = True,
    middle_open: bool = True,
    ring_open: bool = True,
    pinky_open: bool = True,
    thumb_up: bool = False,
) -> list[LM]:
    """Build a synthetic 21-landmark hand matching MediaPipe proportions."""
    pts = [LM(0.50, 0.80)]  # 0: wrist

    # Thumb: 1..4
    if thumb_up:
        pts.extend([LM(0.42, 0.72), LM(0.38, 0.62), LM(0.37, 0.50), LM(0.36, 0.36)])
    elif thumb_open:
        pts.extend([LM(0.42, 0.74), LM(0.35, 0.67), LM(0.28, 0.60), LM(0.22, 0.53)])
    else:
        pts.extend([LM(0.44, 0.73), LM(0.44, 0.66), LM(0.48, 0.62), LM(0.52, 0.60)])

    def add_finger(x_base: float, mcp_y: float, is_open: bool, length: float) -> None:
        mcp = LM(x_base, mcp_y)
        if is_open:
            pip = LM(x_base, mcp_y - length * 0.42)
            dip = LM(x_base, mcp_y - length * 0.74)
            tip = LM(x_base, mcp_y - length)
        else:
            # Curled back toward palm
            pip = LM(x_base, mcp_y - 0.02)
            dip = LM(x_base, mcp_y + 0.03)
            tip = LM(x_base, mcp_y + 0.06)
        pts.extend([mcp, pip, dip, tip])

    add_finger(0.44, 0.58, index_open, 0.22)   # 5..8
    add_finger(0.50, 0.56, middle_open, 0.25)  # 9..12
    add_finger(0.56, 0.58, ring_open, 0.22)    # 13..16
    add_finger(0.62, 0.61, pinky_open, 0.18)   # 17..20
    return pts


def test_open_hand_openness_near_one():
    hand = make_hand(True, True, True, True, True)
    val = compute_openness(hand)
    assert val >= 0.85, f"Expected open hand >= 0.85, got {val}"


def test_fist_openness_near_zero():
    hand = make_hand(False, False, False, False, False)
    val = compute_openness(hand)
    assert val <= 0.15, f"Expected fist <= 0.15, got {val}"


def test_half_open_between_fist_and_open():
    hand = make_hand(False, True, True, False, False)
    val = compute_openness(hand)
    assert 0.25 < val < 0.75, f"Expected mid openness, got {val}"


def test_openness_is_scale_invariant():
    hand_small = make_hand(True, True, True, True, True)
    scaled = [LM(0.2 + p.x * 0.4, 0.2 + p.y * 0.4, p.z) for p in hand_small]
    assert abs(compute_openness(hand_small) - compute_openness(scaled)) < 0.02


def test_finger_states_victory():
    hand = make_hand(False, True, True, False, False)
    # Spread index and middle slightly
    hand[8] = LM(0.40, 0.36)
    hand[12] = LM(0.56, 0.31)
    states = detect_finger_states(hand)
    assert states.index is True
    assert states.middle is True
    assert states.ring is False
    assert states.pinky is False

"""Unit tests for gesture classification, stability, and fire isolation."""

from __future__ import annotations

from app.schemas.tracking import HandPosition
from app.vision.gestures import classify_gesture, compute_fire_intensity
from app.vision.smoothing import TrackingSmoother
from tests.test_openness import LM, make_hand


def test_open_hand_has_soft_idle_glow():
    hand = make_hand(True, True, True, True, True)
    gesture, openness = classify_gesture(hand)
    assert gesture == "open_hand"
    assert openness >= 0.75
    fire = compute_fire_intensity(gesture, openness)
    assert 0.0 < fire <= 0.12


def test_fist_has_maximum_fire():
    hand = make_hand(False, False, False, False, False)
    gesture, openness = classify_gesture(hand)
    assert gesture == "fist"
    assert openness <= 0.20
    fire = compute_fire_intensity(gesture, openness)
    assert fire >= 0.85


def test_victory_never_triggers_fire():
    hand = make_hand(False, True, True, False, False)
    hand[8] = LM(0.39, 0.36)
    hand[12] = LM(0.56, 0.31)
    gesture, openness = classify_gesture(hand)
    assert gesture == "victory"
    # Even though openness is mid-range, fire must be strictly zero
    assert 0.20 < openness < 0.75
    assert compute_fire_intensity(gesture, openness) == 0.0


def test_index_only_never_triggers_fire():
    hand = make_hand(False, True, False, False, False)
    gesture, openness = classify_gesture(hand)
    assert gesture == "index"
    assert compute_fire_intensity(gesture, openness) == 0.0


def test_thumbs_up_never_triggers_fire():
    hand = make_hand(False, False, False, False, False, thumb_up=True)
    gesture, openness = classify_gesture(hand)
    assert gesture == "thumbs_up"
    assert compute_fire_intensity(gesture, openness) == 0.0


def test_smoother_requires_stability_frames():
    smoother = TrackingSmoother(stability_frames=3, no_hand_grace_frames=2)
    pos = HandPosition(x=0.5, y=0.5, z=0.0)

    # First two victory frames must not commit yet
    r1 = smoother.update(pos, "victory", 0.45)
    r2 = smoother.update(pos, "victory", 0.45)
    assert r1.gesture == "none"
    assert r2.gesture == "none"
    assert r1.fire_intensity == 0.0

    # Third consecutive frame commits victory
    r3 = smoother.update(pos, "victory", 0.45)
    assert r3.gesture == "victory"
    assert r3.fire_intensity == 0.0

    # Single noisy frame must not flip victory to closing/fist
    r4 = smoother.update(pos, "fist", 0.1)
    assert r4.gesture == "victory"


def test_smoother_fades_fire_when_no_hand():
    smoother = TrackingSmoother(stability_frames=1, no_hand_grace_frames=0)
    pos = HandPosition(x=0.5, y=0.5, z=0.0)
    for _ in range(10):
        res = smoother.update(pos, "fist", 0.0)
    assert res.fire_intensity > 0.7

    after = smoother.update_no_hand()
    assert after.detected is False
    assert after.gesture == "none"
    assert after.fire_intensity < res.fire_intensity

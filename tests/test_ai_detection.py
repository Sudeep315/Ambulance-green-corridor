"""Tests for AI Ambulance Detection, Multi-Frame Smoothing & Acoustic Siren Fusion."""
import numpy as np
from ai_detection.detector import AmbulanceDetector
from ai_detection.siren_detector import SirenAudioDetector
from datasets.generate_demo_media import render_synthetic_traffic_frame


def test_white_truck_does_not_trigger_false_positive_ambulance():
    detector = AmbulanceDetector(confirm_n=3, confirm_m=5, confidence_threshold=0.62)
    truck_frame = render_synthetic_traffic_frame(2, include_ambulance=False, include_white_truck=True)

    for _ in range(5):
        res = detector.detect_frame(truck_frame, junction_code="J1", use_gate=True)
        assert res["emergency_confirmed"] is False


def test_multi_frame_confirmation_gate_confirms_approaching_ambulance():
    detector = AmbulanceDetector(confirm_n=3, confirm_m=5, confidence_threshold=0.62)
    amb_frame = render_synthetic_traffic_frame(4, include_ambulance=True, ambulance_progress=0.55)

    # Frame 1 & 2 should NOT confirm yet (requires 3 of 5)
    r1 = detector.detect_frame(amb_frame, junction_code="J1", use_gate=True)
    r2 = detector.detect_frame(amb_frame, junction_code="J1", use_gate=True)
    assert r1["ambulance_detected_raw"] is True
    assert r1["emergency_confirmed"] is False
    assert r2["emergency_confirmed"] is False

    # Frame 3 confirms emergency
    r3 = detector.detect_frame(amb_frame, junction_code="J1", use_gate=True)
    assert r3["emergency_confirmed"] is True
    assert r3["confirm_hits"] == 3
    assert r3["confidence"] >= 0.62


def test_siren_audio_detector_and_fusion():
    siren_det = SirenAudioDetector()
    siren_wave = siren_det.generate_synthetic_siren(duration_sec=0.8)
    res = siren_det.analyze_samples(siren_wave)
    assert res.siren_detected is True
    assert res.siren_confidence >= 0.52

    quiet_noise = np.zeros(16000, dtype=np.float32)
    quiet_res = siren_det.analyze_samples(quiet_noise)
    assert quiet_res.siren_detected is False

    fused = SirenAudioDetector.fuse_vision_and_siren(0.75, res.siren_confidence, enabled=True)
    assert fused > 0.75

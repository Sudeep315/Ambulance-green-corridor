"""Siren Audio Detection & Vision-Audio Fusion using NumPy FFT spectral analysis."""
from dataclasses import dataclass
from typing import Dict, List
import numpy as np


@dataclass
class SirenDetectionResult:
    siren_detected: bool
    siren_confidence: float
    dominant_freq_hz: float
    siren_band_ratio: float
    modulation_score: float

    def to_dict(self) -> Dict[str, float | bool]:
        return {
            "siren_detected": self.siren_detected,
            "siren_confidence": round(self.siren_confidence, 3),
            "dominant_freq_hz": round(self.dominant_freq_hz, 1),
            "siren_band_ratio": round(self.siren_band_ratio, 3),
            "modulation_score": round(self.modulation_score, 3),
        }


class SirenAudioDetector:
    """
    Lightweight DSP siren detector inspired by dual-tone emergency siren frequency sweeps (650-1550 Hz).
    Works directly on mono PCM float32 audio chunks without external ML audio dependencies.
    """

    def __init__(self, sample_rate: int = 16000, low_hz: float = 620.0, high_hz: float = 1600.0) -> None:
        self.sample_rate = sample_rate
        self.low_hz = low_hz
        self.high_hz = high_hz

    def analyze_samples(self, samples: np.ndarray) -> SirenDetectionResult:
        if samples is None or len(samples) < 512:
            return SirenDetectionResult(False, 0.0, 0.0, 0.0, 0.0)

        audio = np.asarray(samples, dtype=np.float32)
        if np.max(np.abs(audio)) < 1e-4:
            return SirenDetectionResult(False, 0.0, 0.0, 0.0, 0.0)

        # Windowed FFT across short frames to capture frequency modulation (wail/yelp)
        win_size = min(1024, len(audio))
        hop = max(256, win_size // 2)
        freqs = np.fft.rfftfreq(win_size, d=1.0 / self.sample_rate)
        siren_mask = (freqs >= self.low_hz) & (freqs <= self.high_hz)

        band_ratios: List[float] = []
        peak_freqs: List[float] = []
        hann = np.hanning(win_size)

        for start in range(0, len(audio) - win_size + 1, hop):
            seg = audio[start : start + win_size] * hann
            mag = np.abs(np.fft.rfft(seg))
            total_energy = float(np.sum(mag**2)) + 1e-9
            siren_energy = float(np.sum(mag[siren_mask] ** 2))
            band_ratios.append(siren_energy / total_energy)
            if np.any(siren_mask):
                sub_idx = int(np.argmax(mag[siren_mask]))
                peak_freqs.append(float(freqs[siren_mask][sub_idx]))

        if not band_ratios:
            return SirenDetectionResult(False, 0.0, 0.0, 0.0, 0.0)

        mean_ratio = float(np.mean(band_ratios))
        dominant_freq = float(np.median(peak_freqs)) if peak_freqs else 0.0
        freq_spread = float(np.std(peak_freqs)) if len(peak_freqs) > 1 else 0.0
        # Emergency sirens sweep between tones (~50-350 Hz std dev across frames)
        modulation_score = float(np.clip(freq_spread / 180.0, 0.0, 1.0))

        raw_conf = 0.72 * mean_ratio + 0.28 * modulation_score
        siren_conf = float(np.clip(raw_conf, 0.0, 0.99))
        return SirenDetectionResult(
            siren_detected=siren_conf >= 0.52,
            siren_confidence=siren_conf,
            dominant_freq_hz=dominant_freq,
            siren_band_ratio=mean_ratio,
            modulation_score=modulation_score,
        )

    def generate_synthetic_siren(self, duration_sec: float = 0.8) -> np.ndarray:
        """Generate a realistic dual-tone sweeping emergency siren waveform for demo & testing."""
        t = np.linspace(0, duration_sec, int(self.sample_rate * duration_sec), endpoint=False)
        inst_freq = 980.0 + 320.0 * np.sin(2.0 * np.pi * 2.2 * t)
        phase = 2.0 * np.pi * np.cumsum(inst_freq) / self.sample_rate
        signal = 0.65 * np.sin(phase) + 0.12 * np.sin(2.0 * phase)
        noise = 0.03 * np.random.default_rng(42).standard_normal(len(t))
        return (signal + noise).astype(np.float32)

    @staticmethod
    def fuse_vision_and_siren(vision_confidence: float, siren_confidence: float, enabled: bool = True) -> float:
        """Late-fusion score combining computer vision + acoustic siren confidence."""
        if not enabled or siren_confidence <= 0.0:
            return round(float(vision_confidence), 3)
        fused = 0.74 * vision_confidence + 0.26 * siren_confidence
        if vision_confidence >= 0.50 and siren_confidence >= 0.60:
            fused = min(0.99, fused + 0.08)
        return round(float(np.clip(fused, 0.0, 0.99)), 3)

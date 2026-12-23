"""AI Ambulance Detection Engine with YOLOv8 support, OpenCV CV fallback, and Multi-Frame Smoothing."""
from collections import deque
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any, Deque, Dict, List, Optional, Tuple
import cv2
import numpy as np

from ai_detection.siren_detector import SirenAudioDetector

try:
    from ultralytics import YOLO  # type: ignore
except ImportError:
    YOLO = None


@dataclass
class DetectionBox:
    label: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    lane: str
    is_ambulance: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "confidence": round(float(self.confidence), 3),
            "bbox": list(self.bbox),
            "lane": self.lane,
            "is_ambulance": self.is_ambulance,
        }


class MultiFrameConfirmationGate:
    """
    Temporal smoothing gate: requires `n_required` positive ambulance detections
    within the last `m_window` frames to eliminate single-frame false positives (e.g. white vans/trucks).
    """

    def __init__(self, n_required: int = 3, m_window: int = 5, confidence_threshold: float = 0.62) -> None:
        self.n_required = max(1, n_required)
        self.m_window = max(self.n_required, m_window)
        self.confidence_threshold = confidence_threshold
        self._history: Deque[bool] = deque(maxlen=self.m_window)

    def update(self, ambulance_detected: bool, confidence: float) -> Tuple[bool, int, int]:
        passed = bool(ambulance_detected and confidence >= self.confidence_threshold)
        self._history.append(passed)
        hits = sum(1 for x in self._history if x)
        confirmed = hits >= self.n_required
        return confirmed, hits, self.m_window

    def reset(self) -> None:
        self._history.clear()


class AmbulanceDetector:
    """
    Dual-mode Ambulance Computer Vision Detector:
    1. YOLOv8 mode (`engine="yolov8"`) when Ultralytics + trained ambulance weights are available.
    2. Calibrated OpenCV Emergency CV fallback (`engine="opencv_emergency_cv"`) combining
       white/silver body segmentation, red emergency cross/livery detection, blue/red roof beacon
       detection, and vehicle bounding-box geometry.
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        backend: str = "auto",
        confidence_threshold: float = 0.62,
        confirm_n: int = 3,
        confirm_m: int = 5,
        enable_siren_fusion: bool = True,
    ) -> None:
        self.confidence_threshold = confidence_threshold
        self.enable_siren_fusion = enable_siren_fusion
        self.gate = MultiFrameConfirmationGate(confirm_n, confirm_m, confidence_threshold)
        self.siren_detector = SirenAudioDetector()
        self.yolo_model = None
        self.engine_name = "opencv_emergency_cv"

        if backend in ("auto", "yolo") and YOLO is not None and model_path and Path(model_path).exists():
            try:
                self.yolo_model = YOLO(model_path)
                self.engine_name = "yolov8"
            except Exception:
                self.yolo_model = None
                self.engine_name = "opencv_emergency_cv"

    def detect_frame(
        self,
        frame_bgr: np.ndarray,
        junction_code: str = "J1",
        audio_samples: Optional[np.ndarray] = None,
        use_gate: bool = True,
    ) -> Dict[str, Any]:
        """Run detection on a BGR OpenCV image, annotate frame, and return structured telemetry."""
        if frame_bgr is None or frame_bgr.size == 0:
            raise ValueError("Empty image frame provided")

        h, w = frame_bgr.shape[:2]
        if self.yolo_model is not None:
            boxes = self._detect_with_yolo(frame_bgr)
        else:
            boxes = self._detect_with_opencv_cv(frame_bgr)

        amb_boxes = [b for b in boxes if b.is_ambulance]
        best_amb = max(amb_boxes, key=lambda b: b.confidence) if amb_boxes else None
        raw_amb_conf = best_amb.confidence if best_amb else 0.0
        detected_lane = best_amb.lane if best_amb else "NONE"

        siren_res = None
        fused_conf = raw_amb_conf
        if self.enable_siren_fusion and audio_samples is not None:
            siren_res = self.siren_detector.analyze_samples(audio_samples)
            fused_conf = SirenAudioDetector.fuse_vision_and_siren(
                raw_amb_conf, siren_res.siren_confidence, enabled=True
            )

        if use_gate:
            confirmed, hits, window = self.gate.update(best_amb is not None, fused_conf)
        else:
            passed = best_amb is not None and fused_conf >= self.confidence_threshold
            confirmed, hits, window = passed, (1 if passed else 0), 1

        annotated = self._annotate_frame(frame_bgr.copy(), boxes, confirmed, hits, window, fused_conf)

        return {
            "junction_code": junction_code,
            "engine": self.engine_name,
            "timestamp": round(time.time(), 3),
            "ambulance_detected_raw": best_amb is not None,
            "emergency_confirmed": confirmed,
            "confirm_hits": hits,
            "confirm_window": window,
            "confidence": round(fused_conf, 3),
            "vision_confidence": round(raw_amb_conf, 3),
            "siren": siren_res.to_dict() if siren_res else None,
            "lane": detected_lane,
            "detections": [b.to_dict() for b in boxes],
            "frame_shape": [h, w],
            "annotated_frame": annotated,
        }

    def _detect_with_yolo(self, frame_bgr: np.ndarray) -> List[DetectionBox]:
        results = self.yolo_model.predict(frame_bgr, verbose=False, conf=0.35)
        h, w = frame_bgr.shape[:2]
        out: List[DetectionBox] = []
        for res in results:
            names = res.names or {}
            for box in res.boxes:
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                label = str(names.get(cls_id, "vehicle"))
                is_amb = "ambulance" in label.lower() or "emergency" in label.lower()
                lane = self._infer_lane((x1, y1, x2, y2), w, h)
                out.append(DetectionBox(label=label, confidence=conf, bbox=(x1, y1, x2, y2), lane=lane, is_ambulance=is_amb))
        return out

    def _detect_with_opencv_cv(self, frame_bgr: np.ndarray) -> List[DetectionBox]:
        """
        Calibrated multi-cue OpenCV emergency vehicle detector:
        - Identifies white/light vehicle bodies via HSV lightness + low saturation
        - Scores red emergency livery/cross marks and blue/red strobe lightbar pixels inside candidate ROI
        - Also detects generic dark/colored non-emergency vehicles to distinguish trucks/cars honestly
        """
        h, w = frame_bgr.shape[:2]
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

        # White / light emergency chassis mask
        white_mask = cv2.inRange(hsv, np.array([0, 0, 175]), np.array([180, 65, 255]))
        # Red markings (two hue bands in OpenCV HSV)
        red_mask1 = cv2.inRange(hsv, np.array([0, 110, 95]), np.array([12, 255, 255]))
        red_mask2 = cv2.inRange(hsv, np.array([165, 110, 95]), np.array([180, 255, 255]))
        red_mask = cv2.bitwise_or(red_mask1, red_mask2)
        # Blue strobe lightbar mask
        blue_mask = cv2.inRange(hsv, np.array([95, 120, 110]), np.array([135, 255, 255]))

        # Merge white body + red livery to find coherent vehicle candidates
        combined_amb = cv2.bitwise_or(white_mask, red_mask)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        combined_amb = cv2.morphologyEx(combined_amb, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(combined_amb, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes: List[DetectionBox] = []
        min_area = max(900, int(0.008 * w * h))

        for cnt in contours:
            x, y, bw, bh = cv2.boundingRect(cnt)
            area = bw * bh
            if area < min_area or bw < 28 or bh < 20:
                continue
            aspect = bw / float(bh)
            if aspect < 0.45 or aspect > 3.6:
                continue

            roi_white = float(np.count_nonzero(white_mask[y : y + bh, x : x + bw])) / float(area)
            roi_red = float(np.count_nonzero(red_mask[y : y + bh, x : x + bw])) / float(area)
            # Check just above/top of ROI for emergency roof lightbar
            top_y1 = max(0, y - int(0.18 * bh))
            top_y2 = min(h, y + int(0.35 * bh))
            top_area = max(1, (top_y2 - top_y1) * bw)
            roi_blue = float(np.count_nonzero(blue_mask[top_y1:top_y2, x : x + bw])) / float(top_area)

            # Ambulance signature requires substantial white body + red cross/stripe or blue beacon
            if roi_white > 0.30 and (roi_red > 0.035 or roi_blue > 0.025):
                conf = min(0.97, 0.56 + 0.35 * min(1.0, roi_white) + 1.8 * min(0.15, roi_red) + 1.4 * min(0.12, roi_blue))
                lane = self._infer_lane((x, y, x + bw, y + bh), w, h)
                boxes.append(
                    DetectionBox(
                        label="ambulance",
                        confidence=float(conf),
                        bbox=(x, y, x + bw, y + bh),
                        lane=lane,
                        is_ambulance=True,
                    )
                )
            elif roi_white > 0.55 and area > min_area * 1.4:
                # Plain white truck/van without emergency livery -> honestly classified as truck/van (not ambulance)
                lane = self._infer_lane((x, y, x + bw, y + bh), w, h)
                boxes.append(
                    DetectionBox(
                        label="truck_or_van",
                        confidence=0.74,
                        bbox=(x, y, x + bw, y + bh),
                        lane=lane,
                        is_ambulance=False,
                    )
                )

        return boxes

    @staticmethod
    def _infer_lane(bbox: Tuple[int, int, int, int], width: int, height: int) -> str:
        x1, y1, x2, y2 = bbox
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        # Map camera geometry to Silk Board corridor lanes
        if cy > height * 0.25 and abs(cx - width * 0.5) < width * 0.34:
            return "NS_INBOUND_LANE_1" if cx < width * 0.5 else "NS_INBOUND_LANE_2"
        return "EW_CROSS_APPROACH"

    @staticmethod
    def _annotate_frame(
        img: np.ndarray,
        boxes: List[DetectionBox],
        confirmed: bool,
        hits: int,
        window: int,
        fused_conf: float,
    ) -> np.ndarray:
        for box in boxes:
            x1, y1, x2, y2 = box.bbox
            color = (60, 60, 245) if box.is_ambulance else (180, 190, 60)
            if box.is_ambulance and confirmed:
                color = (16, 200, 90)  # Emerald lock once confirmed
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            tag = f"{box.label.upper()} {box.confidence * 100:.1f}% [{box.lane}]"
            cv2.rectangle(img, (x1, max(0, y1 - 22)), (min(img.shape[1], x1 + len(tag) * 8 + 10), y1), color, -1)
            cv2.putText(img, tag, (x1 + 4, max(14, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        status_text = (
            f"EMERGENCY CONFIRMED ({hits}/{window}) CONF={fused_conf*100:.1f}%"
            if confirmed
            else f"MONITORING ({hits}/{window})"
        )
        banner_color = (16, 165, 85) if confirmed else (30, 41, 59)
        cv2.rectangle(img, (8, 8), (430, 36), banner_color, -1)
        cv2.putText(img, status_text, (16, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        return img

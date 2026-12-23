"""AI Ambulance Computer Vision & Siren Fusion API router."""
import base64
from pathlib import Path
import tempfile
from typing import Optional
import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.runtime import get_runtime
from backend.schemas import DetectionConfigRequest
from datasets.generate_demo_media import ensure_demo_media

router = APIRouter(prefix="/api/detection", tags=["AI Ambulance Detection"])


def _encode_jpeg_b64(frame_bgr: np.ndarray) -> str:
    ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


@router.get("/config")
def get_detection_config():
    rt = get_runtime()
    return {
        "engine": rt.detector.engine_name,
        "confidence_threshold": rt.detector.confidence_threshold,
        "confirm_n": rt.detector.gate.n_required,
        "confirm_m": rt.detector.gate.m_window,
        "enable_siren_fusion": rt.detector.enable_siren_fusion,
    }


@router.post("/config")
def update_detection_config(cfg: DetectionConfigRequest):
    rt = get_runtime()
    if cfg.confidence_threshold is not None:
        rt.detector.confidence_threshold = cfg.confidence_threshold
        rt.detector.gate.confidence_threshold = cfg.confidence_threshold
    if cfg.confirm_n is not None:
        rt.detector.gate.n_required = cfg.confirm_n
    if cfg.confirm_m is not None:
        rt.detector.gate.m_window = max(rt.detector.gate.n_required, cfg.confirm_m)
    if cfg.enable_siren_fusion is not None:
        rt.detector.enable_siren_fusion = cfg.enable_siren_fusion
    return get_detection_config()


@router.post("/analyze-image")
async def analyze_image(
    file: UploadFile = File(...),
    junction_code: str = Form("J1"),
    trigger_corridor: bool = Form(True),
    simulate_siren: bool = Form(False),
):
    raw = await file.read()
    arr = np.frombuffer(raw, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid or unreadable image file")

    rt = get_runtime()
    audio = rt.detector.siren_detector.generate_synthetic_siren() if simulate_siren else None
    res = rt.detector.detect_frame(frame, junction_code=junction_code, audio_samples=audio, use_gate=False)
    annotated = res.pop("annotated_frame")
    res["annotated_image_b64"] = _encode_jpeg_b64(annotated)

    corridor_action = None
    if trigger_corridor and res["emergency_confirmed"]:
        corridor_action = rt.trigger_cv_emergency(
            junction_code=junction_code,
            lane=res["lane"],
            confidence=res["confidence"],
            source=res["engine"],
            siren_score=res["siren"]["siren_confidence"] if res["siren"] else None,
        )
    res["corridor_action"] = corridor_action
    rt.latest_cv_result = res
    return res


@router.post("/analyze-video")
async def analyze_video(
    file: UploadFile = File(...),
    junction_code: str = Form("J1"),
    trigger_corridor: bool = Form(True),
    max_frames: int = Form(24),
):
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty video file")

    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(raw)
        tmp_path = tmp.name

    try:
        return _process_video_file(tmp_path, junction_code=junction_code, trigger_corridor=trigger_corridor, max_frames=max_frames)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@router.post("/run-demo")
def run_demo_detection(
    mode: str = "ambulance_video",  # ambulance_video | ambulance_image | truck_false_positive_test
    junction_code: str = "J1",
    trigger_corridor: bool = True,
    simulate_siren: bool = True,
):
    video_path, amb_img_path, truck_img_path = ensure_demo_media()
    rt = get_runtime()

    if mode in ("ambulance_image", "truck_false_positive_test"):
        img_path = amb_img_path if mode == "ambulance_image" else truck_img_path
        frame = cv2.imread(str(img_path))
        audio = (
            rt.detector.siren_detector.generate_synthetic_siren()
            if (simulate_siren and mode == "ambulance_image")
            else None
        )
        res = rt.detector.detect_frame(frame, junction_code=junction_code, audio_samples=audio, use_gate=False)
        annotated = res.pop("annotated_frame")
        res["annotated_image_b64"] = _encode_jpeg_b64(annotated)
        res["demo_mode"] = mode
        if trigger_corridor and res["emergency_confirmed"]:
            res["corridor_action"] = rt.trigger_cv_emergency(
                junction_code=junction_code,
                lane=res["lane"],
                confidence=res["confidence"],
                source=f"{res['engine']}_demo",
                siren_score=res["siren"]["siren_confidence"] if res["siren"] else None,
            )
        else:
            res["corridor_action"] = None
        rt.latest_cv_result = res
        return res

    return _process_video_file(
        str(video_path),
        junction_code=junction_code,
        trigger_corridor=trigger_corridor,
        max_frames=24,
        simulate_siren=simulate_siren,
    )


def _process_video_file(
    path: str,
    junction_code: str,
    trigger_corridor: bool,
    max_frames: int = 24,
    simulate_siren: bool = False,
):
    rt = get_runtime()
    rt.detector.gate.reset()
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise HTTPException(status_code=400, detail="Unable to open video stream")

    frames_summary = []
    confirmed_frame_res = None
    best_annotated = None
    idx = 0

    try:
        while idx < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            audio = rt.detector.siren_detector.generate_synthetic_siren() if (simulate_siren and idx >= 5) else None
            res = rt.detector.detect_frame(frame, junction_code=junction_code, audio_samples=audio, use_gate=True)
            annotated = res.pop("annotated_frame")
            frames_summary.append(
                {
                    "frame_index": idx,
                    "ambulance_detected_raw": res["ambulance_detected_raw"],
                    "emergency_confirmed": res["emergency_confirmed"],
                    "confirm_hits": res["confirm_hits"],
                    "confirm_window": res["confirm_window"],
                    "confidence": res["confidence"],
                    "lane": res["lane"],
                }
            )
            if res["emergency_confirmed"] and confirmed_frame_res is None:
                confirmed_frame_res = dict(res)
                best_annotated = annotated
            elif best_annotated is None or res["ambulance_detected_raw"]:
                best_annotated = annotated
            idx += 1
    finally:
        cap.release()

    if not frames_summary:
        raise HTTPException(status_code=400, detail="Video contained zero readable frames")

    final_res = confirmed_frame_res or {
        "junction_code": junction_code,
        "engine": rt.detector.engine_name,
        "emergency_confirmed": False,
        "confirm_hits": frames_summary[-1]["confirm_hits"],
        "confirm_window": frames_summary[-1]["confirm_window"],
        "confidence": frames_summary[-1]["confidence"],
        "lane": frames_summary[-1]["lane"],
        "detections": [],
    }
    final_res["frames_processed"] = len(frames_summary)
    final_res["timeline"] = frames_summary
    final_res["annotated_image_b64"] = _encode_jpeg_b64(best_annotated) if best_annotated is not None else ""

    corridor_action = None
    if trigger_corridor and final_res["emergency_confirmed"]:
        corridor_action = rt.trigger_cv_emergency(
            junction_code=junction_code,
            lane=final_res["lane"],
            confidence=final_res["confidence"],
            source=f"{rt.detector.engine_name}_video",
            siren_score=final_res.get("siren", {}).get("siren_confidence") if final_res.get("siren") else None,
        )
    final_res["corridor_action"] = corridor_action
    rt.latest_cv_result = final_res
    return final_res

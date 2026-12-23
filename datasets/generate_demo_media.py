"""Generate synthetic Bengaluru traffic camera images and demo video for CV verification & demo mode."""
from pathlib import Path
from typing import Tuple
import cv2
import numpy as np


DATASETS_DIR = Path(__file__).resolve().parent
DEMO_DIR = DATASETS_DIR / "demo"


def render_synthetic_traffic_frame(
    frame_idx: int,
    include_ambulance: bool = True,
    ambulance_progress: float = 0.5,
    include_white_truck: bool = True,
    width: int = 640,
    height: int = 360,
) -> np.ndarray:
    """Render a realistic perspective traffic CCTV frame at Silk Board Junction."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    # Dark asphalt / twilight Bengaluru sky
    img[:90, :] = (24, 30, 42)
    img[90:, :] = (46, 52, 60)

    # Road shoulders & lane dividers
    cv2.rectangle(img, (0, 90), (110, height), (34, 48, 38), -1)
    cv2.rectangle(img, (width - 110, 90), (width, height), (34, 48, 38), -1)
    cv2.line(img, (110, 90), (110, height), (210, 210, 210), 2)
    cv2.line(img, (width - 110, 90), (width - 110, height), (210, 210, 210), 2)

    # Dashed lane markings
    for y in range(100, height, 36):
        offset = (frame_idx * 6) % 36
        yy = y + offset
        if yy < height - 10:
            cv2.line(img, (width // 2, yy), (width // 2, min(height, yy + 18)), (220, 220, 220), 2)
            cv2.line(img, (215, yy), (215, min(height, yy + 18)), (150, 150, 150), 1)
            cv2.line(img, (425, yy), (425, min(height, yy + 18)), (150, 150, 150), 1)

    # Background cars
    car_specs = [
        (145, 130 + (frame_idx * 2) % 90, 46, 62, (165, 95, 50)),
        (450, 150 + (frame_idx * 3) % 100, 44, 58, (70, 110, 155)),
        (345, 115 + (frame_idx * 2) % 70, 42, 54, (90, 90, 105)),
    ]
    for cx, cy, cw, ch, col in car_specs:
        cv2.rectangle(img, (cx, cy), (cx + cw, cy + ch), col, -1)
        cv2.rectangle(img, (cx + 6, cy + 8), (cx + cw - 6, cy + 22), (30, 40, 50), -1)

    # Plain white commercial truck (tests false-positive discrimination!)
    if include_white_truck:
        tx, ty, tw, th = 445, 195, 68, 86
        cv2.rectangle(img, (tx, ty), (tx + tw, ty + th), (225, 225, 225), -1)
        cv2.rectangle(img, (tx + 8, ty + 10), (tx + tw - 8, ty + 28), (40, 45, 55), -1)
        cv2.putText(img, "CARGO", (tx + 12, ty + 55), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (95, 95, 95), 1)

    # Emergency Ambulance with white body, red cross, red stripe, and flashing blue/red roof strobe
    if include_ambulance:
        ay = int(115 + ambulance_progress * 125)
        ax = 235
        aw, ah = 84, 106
        # White ambulance chassis
        cv2.rectangle(img, (ax, ay), (ax + aw, ay + ah), (245, 248, 250), -1)
        # Windshield
        cv2.rectangle(img, (ax + 10, ay + 10), (ax + aw - 10, ay + 30), (35, 45, 60), -1)
        # Red emergency side stripe & cross
        cv2.rectangle(img, (ax + 4, ay + 42), (ax + aw - 4, ay + 54), (35, 35, 235), -1)
        cx_mid, cy_mid = ax + aw // 2, ay + 78
        cv2.rectangle(img, (cx_mid - 14, cy_mid - 5), (cx_mid + 14, cy_mid + 5), (30, 30, 235), -1)
        cv2.rectangle(img, (cx_mid - 5, cy_mid - 14), (cx_mid + 5, cy_mid + 14), (30, 30, 235), -1)
        # Flashing blue & red roof strobe lightbar
        blue_col = (255, 130, 20) if frame_idx % 2 == 0 else (210, 70, 15)
        red_col = (35, 35, 255) if frame_idx % 2 == 1 else (25, 25, 190)
        cv2.rectangle(img, (ax + 18, ay - 8), (ax + 38, ay + 2), blue_col, -1)
        cv2.rectangle(img, (ax + 46, ay - 8), (ax + 66, ay + 2), red_col, -1)

    # CCTV Overlay timestamp
    cv2.putText(
        img,
        f"SILK_BOARD_CAM_01 | FRAME {frame_idx:03d} | 18:04 IST",
        (12, height - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (200, 220, 235),
        1,
        cv2.LINE_AA,
    )
    return img


def ensure_demo_media() -> Tuple[Path, Path, Path]:
    """Ensure sample demo video and reference images exist under datasets/demo/."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    amb_img_path = DEMO_DIR / "ambulance_silk_board.png"
    truck_img_path = DEMO_DIR / "white_truck_normal.png"
    video_path = DEMO_DIR / "silk_board_demo.avi"

    if not amb_img_path.exists():
        cv2.imwrite(str(amb_img_path), render_synthetic_traffic_frame(4, include_ambulance=True, ambulance_progress=0.55))

    if not truck_img_path.exists():
        cv2.imwrite(str(truck_img_path), render_synthetic_traffic_frame(2, include_ambulance=False, include_white_truck=True))

    if not video_path.exists():
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(str(video_path), fourcc, 6.0, (640, 360))
        for idx in range(24):
            # Frames 0-4: normal traffic + white truck; Frames 5-23: ambulance approaches
            has_amb = idx >= 5
            progress = min(1.0, max(0.0, (idx - 5) / 18.0))
            frame = render_synthetic_traffic_frame(idx, include_ambulance=has_amb, ambulance_progress=progress)
            writer.write(frame)
        writer.release()

    return video_path, amb_img_path, truck_img_path


if __name__ == "__main__":
    v, a, t = ensure_demo_media()
    print(f"Generated demo media:\n  Video: {v}\n  Ambulance Image: {a}\n  Normal Truck Image: {t}")

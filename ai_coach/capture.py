"""화면을 캡처해 AI에게 보낼 작은 JPEG로 만든다. 방송 프로그램과 같은 일반 화면 캡처 방식이다."""

from __future__ import annotations

import io

from PIL import Image


def _to_jpeg(img: Image.Image, max_width: int, quality: int) -> bytes:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def grab(monitor: int = 1, max_width: int = 1280, quality: int = 70) -> bytes:
    import mss  # 화면이 없는 환경(모의 실행)에서도 모듈을 불러올 수 있게 여기서 import

    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[monitor])
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    return _to_jpeg(img, max_width, quality)


def load(path: str, max_width: int = 1280, quality: int = 70) -> bytes:
    """모의 실행용: 저장된 스크린샷 파일을 같은 형식으로 변환한다."""
    return _to_jpeg(Image.open(path), max_width, quality)


def placeholder(max_width: int = 1280) -> bytes:
    """모의 실행용: 스크린샷 파일이 없을 때 쓰는 빈 화면."""
    return _to_jpeg(Image.new("RGB", (max_width, max_width * 9 // 16), (20, 30, 20)), max_width, 70)

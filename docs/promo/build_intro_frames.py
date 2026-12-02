"""
인트로 영상(모션 그래픽) 프레임 생성.

실제 게임 플레이 푸티지가 없고, 라이선스가 확인된 BGM도 없어서(AGENTS.md 규칙 10 —
CREDITS.txt 없이 음악을 쓸 수 없음) 이번 버전은 텍스트·도형만으로 만든 무음 모션
그래픽이다. docs/intro_video_storyboard.md 의 캡션을 그대로 쓴다.
"""

import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_PATH_REGULAR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

NAVY = (16, 22, 38)
ACCENT = (58, 91, 199)
WHITE = (245, 246, 250)
GRAY = (160, 166, 180)

OUT_DIR = os.path.join(os.path.dirname(__file__), "intro_frames")
os.makedirs(OUT_DIR, exist_ok=True)

# shot1·shot2는 더 이상 여기서 만들지 않는다 — 실제 로블록스 플레이 녹화 클립
# (real_clips/shot1.mp4, shot2.mp4)을 쓴다. 자세한 내용은 intro_video_storyboard.md 참고.
# (파일명, 배경색, 줄들: [(텍스트, 폰트경로, 크기, 색)], 보조 라인 유무)
SHOTS = [
    ("shot3", (10, 14, 24), [
        ("collect → score → analyze", FONT_PATH_REGULAR, 54, ACCENT),
        ("데이터로 소재를 찾고, 근거까지 보여줍니다", FONT_PATH, 60, WHITE),
    ]),
    ("shot4", (12, 16, 30), [
        ("Human in the Loop", FONT_PATH, 64, ACCENT),
        ("최종 선택은 항상 사람이 합니다", FONT_PATH, 60, WHITE),
    ]),
    ("shot5", NAVY, [("여기까지 초안이 자동으로 나옵니다", FONT_PATH, 64, WHITE)]),
    ("shot6", NAVY, [
        ("인스피레이션", FONT_PATH, 100, WHITE),
        ("게임 영상 크리에이터의 기획 파트너", FONT_PATH_REGULAR, 48, GRAY),
    ]),
]


def wrap_center_lines(draw, lines, width):
    total_h = 0
    rendered = []
    for text, font_path, size, color in lines:
        font = ImageFont.truetype(font_path, size)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        rendered.append((text, font, tw, th, color))
        total_h += th + 24
    total_h -= 24
    return rendered, total_h


def make_frame(name, bg_color, lines):
    img = Image.new("RGB", (W, H), bg_color)
    draw = ImageDraw.Draw(img)

    rendered, total_h = wrap_center_lines(draw, lines, W)
    y = (H - total_h) / 2
    for text, font, tw, th, color in rendered:
        x = (W - tw) / 2
        draw.text((x, y), text, font=font, fill=color)
        y += th + 24

    # 하단 액센트 바 (브랜드 느낌)
    draw.rectangle([0, H - 10, W, H], fill=ACCENT)

    path = os.path.join(OUT_DIR, f"{name}.png")
    img.save(path)
    print("wrote", path)


if __name__ == "__main__":
    for name, bg, lines in SHOTS:
        make_frame(name, bg, lines)

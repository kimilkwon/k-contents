"""AI 훈수 코치 실행 진입점:  python -m ai_coach"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from . import capture, liveclient, tts


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="ai_coach", description="롤 AI 훈수 코치 프로토타입")
    p.add_argument("--interval", type=float, default=15, help="특별한 일이 없을 때 훈수 간격(초)")
    p.add_argument("--model", default="claude-haiku-5-5", help="Claude 모델 ID")
    p.add_argument("--prompt", help="코치 성격 프롬프트 파일 경로")
    p.add_argument("--voice-id", help="Typecast 음성 ID (--list-voices 로 확인)")
    p.add_argument("--emotion", default="normal", help="Typecast 감정 프리셋 (normal, angry, happy ...)")
    p.add_argument("--no-voice", action="store_true", help="음성 없이 글자로만 출력")
    p.add_argument("--list-voices", action="store_true", help="쓸 수 있는 Typecast 음성 목록을 출력하고 종료")
    p.add_argument("--monitor", type=int, default=1, help="캡처할 모니터 번호 (1이 주 모니터)")
    p.add_argument("--width", type=int, default=1280, help="AI에 보낼 화면 가로 크기(픽셀)")
    p.add_argument("--riot-cert", help="Riot 루트 인증서(riotgames.pem) 경로")
    p.add_argument("--log-dir", default="logs", help="훈수 기록과 음성 파일을 저장할 폴더")
    p.add_argument("--mock", help="게임 없이 시험: 실시간 데이터 대신 쓸 JSON 파일")
    p.add_argument("--mock-image", help="게임 없이 시험: 화면 캡처 대신 쓸 이미지 파일")
    p.add_argument("--once", action="store_true", help="훈수를 한 번만 하고 종료")
    p.add_argument("--dry-run", action="store_true", help="AI를 부르지 않고 보낼 내용만 출력")
    return p.parse_args(argv)


def main(argv=None, brain=None) -> int:
    args = parse_args(argv)

    if args.list_voices:
        for v in tts.list_voices():
            print(f"{v['voice_id']}  {v['voice_name']}  감정: {', '.join(v.get('emotions', []))}")
        return 0

    voice = None
    if not args.no_voice and not args.dry_run:
        if not args.voice_id:
            print("음성을 쓰려면 --voice-id 가 필요합니다. 글자만 보려면 --no-voice 를 붙이세요.", file=sys.stderr)
            return 2
        voice = tts.Typecast(args.voice_id, emotion=args.emotion)

    if brain is None and not args.dry_run:
        from .brain import Brain

        brain = Brain(model=args.model, prompt_path=args.prompt)

    client = liveclient.LiveClient(cert_path=args.riot_cert, mock_file=args.mock)
    session = Path(args.log_dir) / datetime.now().strftime("%Y%m%d_%H%M%S")
    session.mkdir(parents=True, exist_ok=True)
    log = (session / "advice.jsonl").open("a", encoding="utf-8")

    last_event_id = -1
    last_advice_at = 0.0
    recent: list[str] = []
    count = 0
    waiting_shown = False
    print(f"기록 폴더: {session}  (끝내려면 Ctrl+C)")

    try:
        while True:
            data = client.fetch()
            if data is None:
                if not waiting_shown:
                    print("게임을 기다리는 중...")
                    waiting_shown = True
                last_event_id = -1
                time.sleep(2)
                continue
            waiting_shown = False

            names = liveclient.my_names(data)
            fresh = liveclient.new_events(data, last_event_id)
            if fresh:
                last_event_id = max(e.get("EventID", -1) for e in fresh)
            happened = [d for d in (liveclient.describe_event(e, names) for e in fresh) if d]

            due = time.monotonic() - last_advice_at >= args.interval
            if not happened and not due:
                time.sleep(1)
                continue

            trigger = "방금 일어난 일: " + "; ".join(happened) if happened else "정기 점검"
            state = liveclient.summarize(data)
            game_time = data.get("gameData", {}).get("gameTime", 0)

            t0 = time.perf_counter()
            if args.mock:
                jpeg = capture.load(args.mock_image, args.width) if args.mock_image else capture.placeholder(args.width)
            else:
                jpeg = capture.grab(args.monitor, args.width)
            capture_s = time.perf_counter() - t0

            if args.dry_run:
                print(f"--- 계기: {trigger}\n{state}\n(이미지 {len(jpeg) / 1024:.0f}KB)")
                return 0

            try:
                advice = brain.advise(jpeg, state, trigger, recent)
            except Exception as e:  # 한 번 실패해도 방송은 계속돼야 한다
                print(f"[AI 오류] {type(e).__name__}: {e}", file=sys.stderr)
                last_advice_at = time.monotonic()
                continue
            last_advice_at = time.monotonic()
            if advice is None:
                continue

            count += 1
            mm, ss = int(game_time) // 60, int(game_time) % 60
            print(f"[{mm:02d}:{ss:02d}] {advice.text}")

            tts_s = None
            if voice:
                try:
                    t1 = time.perf_counter()
                    wav = voice.synthesize(advice.text)
                    tts_s = time.perf_counter() - t1
                    (session / f"{count:04d}.wav").write_bytes(wav)
                    tts.play(wav)
                except tts.TTSError as e:
                    print(f"[음성 오류] {e}", file=sys.stderr)

            record = {
                "n": count,
                "game_time": round(game_time, 1),
                "trigger": trigger,
                "text": advice.text,
                "capture_s": round(capture_s, 2),
                "first_token_s": round(advice.first_token_s, 2),
                "model_s": round(advice.total_s, 2),
                "tts_s": round(tts_s, 2) if tts_s is not None else None,
            }
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
            log.flush()
            recent = (recent + [advice.text])[-5:]

            if args.once:
                return 0
    except KeyboardInterrupt:
        print("\n종료합니다.")
        return 0
    finally:
        log.close()


if __name__ == "__main__":
    sys.exit(main())

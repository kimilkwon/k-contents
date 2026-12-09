"""화면 + 게임 상태를 Claude에 보내 한 문장 훈수를 받는다."""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from pathlib import Path

import anthropic

DEFAULT_PROMPT = Path(__file__).parent / "prompts" / "coach_ko.md"


@dataclass
class Advice:
    text: str
    first_token_s: float  # 요청 후 첫 글자가 나오기까지
    total_s: float  # 문장이 끝나기까지


class Brain:
    def __init__(self, model: str = "claude-haiku-5-5", prompt_path: str | None = None, client=None):
        self.model = model
        self.system = Path(prompt_path or DEFAULT_PROMPT).read_text(encoding="utf-8")
        # 인증은 SDK가 알아서 찾는다 (ant auth login 또는 ANTHROPIC_API_KEY).
        self.client = client or anthropic.Anthropic()

    def advise(self, jpeg: bytes, state: str, trigger: str, recent: list[str]) -> Advice | None:
        recent_text = "\n".join(f"- {r}" for r in recent) or "(없음)"
        user_text = (
            f"[이번 훈수의 계기]\n{trigger}\n\n"
            f"[게임 상태]\n{state}\n\n"
            f"[최근 훈수]\n{recent_text}\n\n"
            "지금 할 일을 한 문장으로 지시해."
        )
        start = time.perf_counter()
        first = None
        parts: list[str] = []
        with self.client.messages.stream(
            model=self.model,
            max_tokens=200,
            system=self.system,
            # 빠른 응답이 목적이라 생각 과정을 끄고 가장 낮은 노력 단계로 둔다.
            thinking={"type": "disabled"},
            output_config={"effort": "low"},
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": base64.standard_b64encode(jpeg).decode("ascii"),
                            },
                        },
                        {"type": "text", "text": user_text},
                    ],
                }
            ],
        ) as stream:
            for chunk in stream.text_stream:
                if first is None:
                    first = time.perf_counter() - start
                parts.append(chunk)
            final = stream.get_final_message()

        if final.stop_reason == "refusal":
            return None
        text = " ".join("".join(parts).split())
        if not text:
            return None
        return Advice(text=text, first_token_s=first or 0.0, total_s=time.perf_counter() - start)

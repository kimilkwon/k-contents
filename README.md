# k-contents

## AI 훈수 코치 (프로토타입)

롤을 하는 동안 AI가 화면과 점수판 정보를 보고 한 문장씩 음성으로 훈수를 두는 프로그램입니다.
"AI가 훈수 두는 대로 해보겠습니다" 콘텐츠 촬영용입니다.

### 동작 방식

1. 롤 클라이언트가 내 PC에 제공하는 공식 실시간 데이터(Live Client Data API)를 1초마다 읽습니다.
2. 죽음, 킬, 용·바론·포탑 같은 일이 생기면 즉시, 그 외에는 15초마다 화면을 캡처합니다.
3. 화면과 상태 요약을 Claude(기본 Haiku 5.5)에 보내 한 문장 지시를 받습니다.
4. Typecast로 음성을 만들어 스피커로 재생합니다.
5. 지시 내용, 게임 시각, 단계별 소요 시간을 `logs/날짜_시각/advice.jsonl` 에, 음성을 같은 폴더의 WAV 파일로 남깁니다.

게임 메모리를 읽거나 입력을 대신하지 않습니다.

### 준비 (롤이 설치된 Windows PC)

1. Python 3.10 이상을 설치합니다.
2. 이 폴더에서 필요한 패키지를 설치합니다.

   ```bash
   pip install -r requirements.txt
   ```

3. Claude API 인증을 설정합니다. `ant auth login` 으로 로그인하거나 `ANTHROPIC_API_KEY` 환경 변수를 설정합니다.
4. 음성을 쓰려면 `TYPECAST_API_KEY` 환경 변수를 설정합니다.

### 실행

게임 없이 먼저 시험합니다. AI를 부르지 않고 보낼 내용만 확인:

```bash
python -m ai_coach --mock ai_coach/mock/allgamedata.json --dry-run
```

게임 없이 AI 답까지 확인 (글자만):

```bash
python -m ai_coach --mock ai_coach/mock/allgamedata.json --no-voice --once
```

음성 목록 확인:

```bash
python -m ai_coach --list-voices
```

실제 게임에서 실행 (롤은 테두리 없는 창 모드 권장):

```bash
python -m ai_coach --voice-id <음성ID> --emotion angry
```

### 주요 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--interval` | 15 | 특별한 일이 없을 때 훈수 간격(초) |
| `--model` | claude-haiku-5-5 | Claude 모델 ID |
| `--prompt` | ai_coach/prompts/coach_ko.md | 코치 성격과 규칙 |
| `--width` | 1280 | AI에 보낼 화면 가로 크기. 줄이면 빨라지고 정확도는 떨어짐 |
| `--monitor` | 1 | 캡처할 모니터 번호 |
| `--no-voice` | | 음성 없이 글자로만 출력 |

코치 성격을 바꾸려면 `ai_coach/prompts/coach_ko.md` 를 복사해 고친 뒤 `--prompt` 로 지정합니다.

### 주의

- Riot 정책상 회색지대입니다. 부계정으로, 랭크가 아닌 일반 게임이나 AI 상대전에서만 쓰세요.
- 프롬프트는 화면과 점수판에 보이는 정보만 근거로 삼도록 되어 있습니다. 상대 스펠·궁극기 추적 기능은 넣지 마세요.
- 개인용 프로토타입이며 배포용이 아닙니다.

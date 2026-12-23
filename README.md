# ORBIT 08 DJ

Windows에서 로컬로 실행하는 듀얼 턴테이블 DJ 머신입니다. 한국어와 영어를 지원합니다.

## 설치

Python 3.11과 Microsoft Edge, Rubber Band 필터가 포함된 FFmpeg를 설치하세요. FFmpeg를 PATH에 추가하고 프로젝트 폴더에서 PowerShell로 실행하세요.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ffmpeg -hide_banner -filters | Select-String rubberband
.\.venv\Scripts\python.exe -c "from demucs.pretrained import get_model; get_model('htdemucs')"
```

마지막 명령은 인터넷에서 Demucs 가중치를 한 번 내려받습니다. 설치가 끝나면 **DJ 실행.cmd**를 더블클릭하세요. 실행 오류는 orbit.log에서 확인할 수 있습니다.

## 사용법

- Space로 A, Shift + Space로 B를 재생하거나 정지합니다. 숫자 1~8은 공용 패드입니다.
- 덱별 속도와 음정, 에코, 코러스, 리버브를 조절합니다. 모니터 기능에는 서로 다른 출력 장치 두 개가 필요합니다.
- 곡을 불러오면 Demucs가 로컬에서 보컬을 분리합니다. 보컬 리무브는 mr 폴더에 반주를, MR 리무브는 voice 폴더에 보컬을 저장합니다.
- AI 리믹스는 박자에 맞춰 비트를 추가합니다. AI 매시업은 A 보컬의 템포와 음정을 B 반주에 맞춥니다. 실제 곡에서 추정 결과가 어긋날 경우 수동 보정하세요.
- 음원과 분석 캐시, 모델, 실행 로그는 저장소에 포함하지 않습니다.

# ORBIT 08 DJ

ORBIT 08 DJ is a dual-deck DJ app that runs locally on Windows. The interface is available in English and Korean.

## Installation

Install Python 3.11, Microsoft Edge, and a build of FFmpeg that includes the Rubber Band filter. Add FFmpeg to your PATH, then open PowerShell in the project folder and run the following commands.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ffmpeg -hide_banner -filters | Select-String rubberband
.\.venv\Scripts\python.exe -c "from demucs.pretrained import get_model; get_model('htdemucs')"
```

The FFmpeg check should list the `rubberband` filter. The last command downloads the Demucs model weights once and requires an internet connection.

Double-click [DJ 실행.cmd](DJ%20실행.cmd) to launch the app. If it fails to start, check `orbit.log`.

## Using the decks

- Press **Space** to play or pause Deck A and **Shift + Space** to play or pause Deck B. Use **1–8** to trigger the shared pads.
- Adjust speed, pitch, echo, chorus, and reverb independently on each deck.
- To monitor a deck privately, select separate audio outputs for the audience and your headphones.

## Vocal separation and mixing

When you load a track, Demucs separates the vocals locally.

- **Remove vocals** saves the instrumental in `mr/`.
- **Isolate vocals** saves the vocals in `voice/`.
- **AI Remix** adds drum patterns in time with the track.
- **AI Mashup** adjusts the tempo and pitch of Deck A’s vocals to match Deck B’s backing track. If the automatic match sounds off, adjust the vocal timing and pitch manually.

Audio files, analysis caches, model weights, and runtime logs are excluded from the repository.

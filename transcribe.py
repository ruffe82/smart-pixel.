"""Explicit offline transcription of one verified PIXEL recording."""
import os,sys,json,hashlib
from pathlib import Path
from command_marks import align_words
ROOT=Path(__file__).resolve().parent
folder=Path(sys.argv[1]).resolve()
if folder.parent != (ROOT/"sessions").resolve(): raise ValueError("Invalid session")
meta=json.loads((folder/"context.json").read_text(encoding="utf-8"))
src=folder/"voice.wav"
if not src.resolve().is_relative_to(folder) or hashlib.sha256(src.read_bytes()).hexdigest()!=meta["files"]["voice.wav"]: raise ValueError("Recording hash mismatch")
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",HF_HOME=str(ROOT/"temp"/"hf"),TEMP=str(ROOT/"temp"),TMP=str(ROOT/"temp"))
from faster_whisper import WhisperModel
model=WhisperModel(os.environ.get("PIXEL_WHISPER_MODEL",str(ROOT/"models"/"whisper")),device="cpu",compute_type="int8",local_files_only=True,cpu_threads=4)
segments,_=model.transcribe(str(src),language="ru",beam_size=1,word_timestamps=True,vad_filter=False)
offset=meta["audio"]["start_ms"]
lines=[]; words=[]
for segment in segments:
    lines.append(segment.text.strip())
    words.extend({"word":w.word,"start_ms":offset+round(w.start*1000),"end_ms":offset+round(w.end*1000)} for w in (segment.words or []) if w.start is not None and w.end is not None)
result={"schema":"smart-pixel.transcript.v1","session_id":meta["id"],"audio_sha256":meta["files"]["voice.wav"],"text":" ".join(lines),"words":words,"command_speech":align_words(meta["commands"],words,meta.get("erased_timing",[])),"alignment":"temporal_estimate"}
tmp=folder/"transcription.partial"
tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
os.replace(tmp,folder/"transcription.json")
print("OK")

# SMART PIXEL
**Don't explain. Just point.**

![SMART PIXEL — real AI-edited dog demonstration](demo/dog-preview.webp)

A free, open-source Windows visual-command utility by **ruffe82**, developed with ChatGPT. **0.1.27-preview.**

Point, draw, speak, press **Send**. The receiving AI interprets the visual instructions. PIXEL is a bridge, not a generative model.

## Real example: cat to dog
In a live test, the user marked three areas and said: "Change text. Delete this. Change dog." ChatGPT changed the checklist to English, removed the wall sign and replaced the cat with a golden retriever. The image above is the actual generated result, reduced for the repository preview.

## Download and run
[Download Smart PIXEL 0.1.27-preview for Windows (ZIP)](downloads/smart-pixel-0.1.27-preview-windows.zip)

The Windows ZIP contains **SmartPIXEL.exe**, **ChatSend.exe**, source and tests. The EXE is a launcher, not a standalone installer. Extract the entire archive to a writable directory; do not move the EXE alone.

Requirements: Windows, Python 3.10+ with Tkinter, Pillow, .NET Framework 4.x UI Automation, and Chrome for automatic sending. Install the dependencies using `python -m pip install -r requirements.txt` in your chosen Python environment. Run SmartPIXEL.exe (Python must be on PATH), or START.cmd.

For offline speech, install requirements-voice.txt and provide a compatible local faster-whisper model in models/whisper, or set PIXEL_WHISPER_MODEL. Model weights are not bundled. Set PIXEL_PYTHON to a compatible python.exe if speech uses a separate environment. No automatic model download.

## Workflow
1. Open a ChatGPT conversation in Chrome.
2. Hold right Ctrl, mark the screen and speak; release Ctrl to finish. Double-tap right Ctrl for hands-free capture.
3. Press Send. The app transcribes locally, identifies the selected conversation, brings Chrome forward and submits a local packet reference.
4. Start a new capture for the next task. Previous marks are not carried over.
5. Turn OFF or Exit disables capture. Use left Ctrl+Z to undo the last mark.

**Important:** automatic handoff sends a reference to a local packet, not the image itself. The AI must have a separately authorized local file/command bridge capable of reading edit_packet.py and the marked context_view.png. Ordinary browser ChatGPT cannot read local paths on its own. This is not an official ChatGPT integration. Without such a bridge, use the gear's Text and Image copy tools and paste the relevant material manually. Review copied images before uploading; they can contain the full captured screen.

The current auto-send preview requires one identifiable Chrome conversation with an empty input field. It will not overwrite an existing draft or interrupt a busy chat. A changed or ambiguous target, unavailable UI Automation, or timeout stops the attempt. It never automatically retries an uncertain send.

## Demonstrations
![Scene editing demo](demo/street-demo.gif)

![Street editing demo](demo/windows-demo.gif)

Earlier motion-path demonstration (drawing only, not a generated animation):
![Frog motion marks](demo/frog-motion-marks.png)

## Verified on the development PC
- Russian and English voice instructions, multiple marks and unified intent.
- Image edits, word translation and questions about external applications.
- Explicit Send, automatic Chrome focus and submission from another application.
- Local mocked checks for duplicate prevention, busy chat, timeout and OFF cancellation.
- Four public smoke tests pass.

See TESTS.md for scope. Clean-machine installation, other browsers, standalone bundling and nonempty-draft support are not verified. No benchmarked token or time savings claimed.

## Privacy
No built-in API calls, telemetry or automatic upload of screenshots/audio. Explicit Send submits a text reference using the existing Chrome conversation. The connected AI may separately access only the authorized effective packet and marked context. A full primary-monitor capture and audio are stored locally; the active session is retired on a new capture or OFF/Exit. Do not capture sensitive material. Keep the assistant's local permissions restricted.

MIT license. Third-party dependencies have their own licenses. Contributions are welcome; use synthetic reproductions rather than private screen captures or audio.

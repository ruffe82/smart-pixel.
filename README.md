# SMART PIXEL - Push-to-Talk Cursor
**Don't explain. Just point.** — by ruffe82, developed with ChatGPT.

Free, open-source Windows desktop prototype for AI image generation, visual editing and everyday interaction with artificial intelligence. Version 0.1.9-preview.
Point at a visual detail and speak or type an instruction. Hold right Ctrl for
editing; double-tap right Ctrl for Helper, a question about a selected region.

**Pixel-precise instructions. Smarter AI generations.**

Mark a location or movement path in screen-pixel coordinates. The receiving AI interprets those visual instructions; exact output-pixel placement is not guaranteed.

Works like a walkie-talkie for your cursor: hold a key, point, draw and speak. Release the key to finish your visual command.

Designed for image generation and editing, video and animation instructions, camera movement (pan, zoom, rotation), 3D/VFX feedback and everyday AI assistance. These are use cases for visual commands, not built-in generation or camera-control engines.

## The desktop panel

![SMART PIXEL Windows interface](demo/panel.png)

Compact, frameless panel with ON/OFF, drawing tools and send controls. The current UI is Russian.

## Real demonstration
![Frog motion marks](demo/frog-motion-marks.png)

A real capture of a marked motion path. The recording is not included; animation was not generated in this test.

### Image generation and editing: real examples

The animations below reconstruct the actual pointer marks and display the original AI-generated edits. No audio or private session data is included.

**Scene editing: three characters and a background creature**

![Scene editing demo](demo/street-demo.gif)

**Street editing: remove a lamp, change a window, add a kitten**

![Street editing demo](demo/windows-demo.gif)

**Less prompting. Less computing. More creating.** Clearer visual instructions may reduce unnecessary retries; energy and token savings have not been measured.

## Start
Requires Windows, Python 3.10+ with Tkinter, and Pillow. Extract to a writable
directory. Install dependencies in a virtual environment, then run START.cmd.
The UI is currently Russian. Voice is optional: install requirements-voice.txt
and provide a compatible local faster-whisper model in models/whisper or set
PIXEL_WHISPER_MODEL to its directory. Model weights are not included.
Dependencies and model acquisition are separate, explicit user actions.

## Workflow
- Hold right Ctrl, mark the screen, speak, then release; use the pencil for text.
- Double-tap right Ctrl, circle one area, ask a question, click Спросить.
- The gear contains settings and additional tools; OFF disables the hotkey.
- Eraser removes a command; Ctrl+Z restores it. Review remaining voice commands
  after erasing, because temporal speech attribution is approximate.
- Отправить prepares a text prompt in the clipboard. Paste it into your AI
  chat, then use ⚙ → Кадр to copy the image and paste it into that chat.
  This is manual handoff, NOT automatic AI integration. The image is annotated
  in edit mode, and cropped in Helper mode. Original and separate overlay are
  also saved locally if needed.

## Privacy and limitations
No built-in network requests, telemetry, or cloud transport. Capture happens
only after a user gesture; a full primary-monitor frame is held in memory.
Edit sessions save that frame; Helper saves only the selected bounding rectangle
plus a small margin. Sessions and optional raw voice stay in the local sessions
and temp folders. Clipboard contents can be read by other local applications.
Do not capture sensitive data or paste it into a third-party AI without consent.
Original audio is retained locally even after erasing a command; it is not part
of the exported prompt. No automatic deletion or encryption is implemented.
This is an experimental desktop utility, not an official ChatGPT plugin.
Automatic sending, inline AI answers, multi-monitor support, cross-platform
support and accurate real-world ruler calibration remain future work.
Right Ctrl is reserved while ON. Elevated or protected windows may not work.
No claim of benchmarked generation savings.

## Contributing
Issues and pull requests are welcome. Prefer small, tested changes, especially
privacy, speech alignment, portable integrations and accessibility.
Never attach personal screenshots, audio, tokens or private session files.
MIT license; third-party dependencies retain their own licenses.

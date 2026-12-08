# 0.1.27-preview — acceptance record
8 December 2026

## Live tests on the development Windows PC
- Cat-to-dog example: three marked commands interpreted, checklist translated, wall sign removed, cat replaced by dog. Owner accepted.
- Word translation: marked "Delete", asked for translation in Russian; correct result.
- External application: marked a Git authorization message in a terminal, asked "What is it?" / "Что это?". Correct explanation.
- Automatic Send: owner explicitly clicked Send, local transcription completed, Chrome received the packet. Local delivery log reported SENT.
- Cross-window test: owner confirmed browser switched automatically and the command arrived. SENT recorded.

## Automated tests
Five synthetic async lifecycle checks: nonblocking send / duplicate guard; confirmed-send state; busy-chat rejection; timeout; OFF cancellation. These use mocks and do not constitute five real network submissions.
Public smoke tests: gesture; erase and export; question prompt; unconfirmed command guard (4 passed).

## Limitations
The public copy adjusts workstation-specific Python/model/packet paths to portable paths. The launcher requires Python and dependencies; it is not a self-contained executable. The public distribution has not been tested on a separate clean PC. An authorized local assistant bridge is necessary for automatic reference interpretation. A nonempty draft is deliberately not overwritten. Only the approved generated demo images and synthetic tests are published, not live session directories, audio or desktop captures.

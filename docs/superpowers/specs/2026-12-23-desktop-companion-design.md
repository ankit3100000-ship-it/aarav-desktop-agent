# Desktop companion: hands-free talk and a walking 3D character

**Why:** the owner wants a companion that lives on the desktop and talks like a person, not an app
with buttons. Approved on 2026-12-23.

## Goals
- AARAV hears the owner without any button and answers about a second after they stop speaking.
- A 3D character walks, stops and sits on the desktop with no window around it, and faces the owner
  while talking. It can be dragged. Right-click gives Chat, Memory, Settings and Quit.

## Rules
- Hands-free listening is off until the owner turns it on. The choice is then remembered.
- A sign is always visible while the microphone is open, and one click closes it.
- Audio is never saved and never leaves the laptop.
- AARAV does not listen while he speaks, or he would answer himself. A click stops his speech.
- Free tools only. The graphics card stays available for the chat model.

## Not goals
Matching every sound with the mouth, recognising who is speaking, interrupting by voice.

## Approaches for the 3D body
1. **VRoid Studio (chosen):** free, made on the laptop, looks similar to the owner's picture.
2. Online image-to-3D: closer likeness, but uploads the picture and may cost money.
3. Ready-made free models: no work, but no likeness and usually no moving mouth.

## Order
1. Hands-free talk with the current character. No new download.
2. A small trial: can Qt Quick 3D (PySide6-Addons) show a moving 3D body with a moving face, on a
   transparent window, without slowing the chat model?
3. The desktop companion, only if the trial works.

## Trial result (2026-12-23)
Qt Quick 3D 6.12.1 loaded a small generated GLB file. On a transparent, frameless window it moved a
bone and a face shape from code. Graphics memory on the NVIDIA card did not grow, so the chat model
is not affected. Not tried yet: a real VRoid file, its toon materials, hair movement and walking.

## Built (2026-12-23)
Tested with the owner's first VRoid export, the sample model AvatarSample_R. VRoid's conditions for
its sample models allow this use without credit. Walking, sitting, talking, dragging, the menu and a
hands-free talk with a synthetic voice worked in the real app. The owner's own voice is not tested.

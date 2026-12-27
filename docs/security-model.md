# Security model

## Enforced today
- AARAV can open any Start menu app and find files on the whole C: drive, because the owner asked for
  it. Uninstallers, the registry editor, reset and recovery tools stay closed (`never_open`). Windows'
  and programs' own folders are not searched. He cannot run commands, delete, move or send anything.
- Opening Command Prompt or PowerShell only shows its window. AARAV cannot type into it.
- At the start he asks "girl or boy?" and to be told an age under 18. "Girl" switches light flirting
  on, as the owner asked; later it needs a yes with "over 18". It never starts from the sound of a voice, and ends when someone
  says stop, gives an age under 18 or mentions their school. This rests on what people say: AARAV
  cannot check an age.
- Fixed rules in code recognise these requests. The AI model cannot start any of them.
- He sees file names and dates, never what is inside a file. File names are shown to
  the user but not given to the model, because a name could contain instructions.
- Only documents, pictures, videos and music are opened. Programs, scripts, shortcuts and web pages
  are refused, and the file must still be inside an approved folder at that moment.
- "Khol diya" is said only when Windows accepted the request. It does not prove what the app did next.
- With hands-free on, a voice from a TV could open an app, or show file names on screen.
- Reminder texts are stored unencrypted in the user's folder, only when the user asks for a reminder,
  also in a private chat.
- Starting with Windows is optional: one entry in the user's Run list, switched on and off in the menu, no administrator rights.
- Talk about feelings is not saved. Only counts such as "breathing helped 2 of 3 times" are kept.
- The config loader refuses any model server that is not on this computer.
- System proxies are ignored, so chat traffic stays local.
- Memory is saved only after a yes. Passwords, PINs, long ID or card numbers and mental-health
  details are refused. Profiles are separated in every database query.
- Deleted memories are overwritten in the database file, and the current chat is cleared.
- In the terminal, the microphone opens only after Enter in voice mode and closes on the next Enter. At most 60
  seconds are kept. Audio stays in RAM and is never written to disk or sent anywhere.
- Replies are checked too: a promise to act (alarm, message) gets an automatic correction.
- Hands-free mode is off until the owner turns it on; the choice is remembered. While it is on, the
  microphone is open whenever the window or the 3D character is visible and AARAV is not thinking or
  speaking. The red sign above him, the red button and the red tray icon show it. One click on the
  sign closes it. When both the window and the character are hidden, the microphone is closed.
- The speech bubble shows the conversation on the screen, so people nearby can read it.
- Hands-free cannot tell who is speaking, so a TV or a visitor can also get an answer.
- Closing the window stops speech and throws away a recording in progress.
- Weather, news, scores and prices get a "you have no internet" note, so they are not invented.
- Conversations live in RAM only and are never logged by AARAV.
- The only secret is the owner's optional Tavily key. It is kept in the Windows Credential Manager, never in a file, log or
  the project. Programs running as this Windows user can read it. It is sent only to Tavily, in a header.
- With web search on, a fact question goes to Tavily in English, with the name from the answer before if it says "he"
  or "it". Tavily may use it for its service and pass it to another search company. The rules that hold back personal
  talk match known words and can miss some.
- Possible self-harm language gets a fixed reply with helplines (112, Tele-MANAS 14416) from code;
  that message is not sent to the model.

## Known limits today
- `memory.db` and exports are not encrypted. Anyone using this Windows account can read them.
- Profiles have no password. They prevent mix-ups, not a determined person.
- Deleting a memory does not delete files exported earlier.
- The sensitive-text check matches known words and will miss some private information.
- Speech recognition makes spelling mistakes, so a spoken crisis message or request can be missed.
- The crisis check matches known phrases. It will miss indirect or unusual wording.
- After the fixed crisis reply, the next message goes to the model unless it also matches.
  Its follow-up replies are not reliable.
- Requests for actions add a "you cannot do this" note for the model. Unusual wording can
  slip past, so a false promise is still possible.
- No-diagnosis behaviour is only an instruction to the model, which it can ignore.
- Ollama is separate software with its own logs and settings.

## Permission policy (from Phase 5)

| Action | Policy |
|---|---|
| Conversation, questions | automatic |
| Reading approved files, opening approved apps, searching permitted folders | automatic |
| Moving files | confirmation |
| Deleting files, sending messages, installing software | explicit confirmation |
| Shell commands | restricted allowlist |
| Financial transactions | never autonomous |

- The model may only *request* a tool. Code validates inputs and checks permission.
- Documents and web pages are untrusted data and cannot change these rules.
- Success is reported only after the tool confirms it.
- AARAV never runs as administrator by default.

# Voice CRM Agent

English | [Українська](README.uk.md)

A voice agent that works in EspoCRM while you talk to it and watch the screen: it adds a contact, finds one, changes one and sets reminders. It fills in the real web form in a browser, reads the data back, waits for a clear "yes", saves, then reloads the stored record and compares it with what was agreed.

Try: "Find Emma Anderson and change the city to Lviv" or "Remind me to call Emma Anderson tomorrow at three".

![Demo: the agent adds a contact, accepts a correction, sets a reminder and changes the city](docs/demo.gif)

The same talk [as a video with sound](docs/demo.mp4) (100 s; both voices are synthetic, speech is 8% faster and the pauses are 3 times shorter than in the real talk; the picture above is faster still).

You can interrupt it, correct a field, ask a question in the middle or type instead of speaking. Company, city, country and a note are optional: they are filled when you mention them, and a new company is created only after your "yes". English and Ukrainian. The assistant on the page is a 3D android whose lips follow the voice; without a graphics card the page shows a simple drawing instead.

**Live demo:** https://voice-crm-agent-271417283995.us-central1.run.app (English and Ukrainian, public EspoCRM demo, the link [with the access code](https://voice-crm-agent-271417283995.us-central1.run.app/#code=7f1d1364) opens it directly; made-up data only, please)

## Why it is built this way

A language model is good at conversation and bad at promises: it can call "save" too early or say "saved" when nothing was saved. So **the model proposes and the code decides**:

| Rule | How it is enforced |
|---|---|
| Nothing happens before you speak | a tool that the model calls during the greeting waits for the first word of the user |
| No saving without consent | `save_contact` works only after the agent has spoken about the current form version (its name or a question) and the user has then said a clear "yes", or pressed Confirm; after a "no" a new read-back is needed |
| "Yes, but change the name" is not a yes | only known words of agreement and the values on the screen count; any other word means "ask again" |
| "Yes... no, wait" | saving waits until the microphone is quiet for about a second and the last words are in the transcript |
| A change cancels an earlier "yes" | every edit raises the form version, and the "yes" belongs to one version |
| "Saved" must be true | the record is reopened from the server and compared field by field |
| An unclear result is not repeated | if the CRM does not answer, the agent says so and does not press Save again for that form |
| The right person is changed | the agent changes only a contact found by the search, a choice between several is yours, and the old and the new value are read back; a request to change somebody never creates a new contact |
| A reminder on the right day | the model gets a calendar, and the code compares its date with the weekday or "tomorrow" you said; past dates are refused, "at three" at night is asked about |
| No invented email ending | an ending the user did not say (a guessed ".com") is refused |
| Spelled letters win | the user spelled K O W A L S K Y, the form has "Kowalski": the agent has to correct it or ask first |
| Wrong numbers and addresses are explained | digits are counted by the rules of each country ("there are eight digits, there must be ten"), a likely typo like gmial.com is asked about; after a refusal the model needs new digits from the user. Numbers can be dictated in pieces |
| A false "it is saved" is corrected | common phrases of this kind are checked against the real state, and the agent corrects itself |

## How it works

```
browser: microphone, sound, CRM picture, chat
   |  one WebSocket
FastAPI: session, limits, access code
   |-- voice: Gemini Live (speech to speech), reserve: Groq (Whisper + LLM + browser voice)
   |-- tools with rules: open form, set field, find, change, remind, read, ask to confirm, save, cancel
   |-- Playwright: types into EspoCRM, sends the picture back
```

- **Interruptions**: when the user starts talking, the sound stops at once and late audio of the old answer is dropped.
- **Failures**: if the voice provider disconnects, the next key, model or provider takes over with the current state of the form. A save that has already started is finished and its result reported, unless the server itself is stopped.
- **Limits**: one session at a time, 10 minutes, 60 sessions a day (counted in memory, a restart resets it), one browser. The container runs within 1 GB (about 400 MB in use during a session).

## Results

A simulated user talks to the running agent by voice or text, and the CRM's API is the judge: every field must match, and nothing extra may be stored. 24-25 December 2026, Gemini Live, local EspoCRM:

| | |
|---|---|
| First full check, 15 scenarios, 2 rounds | 30 of 30 passed |
| After adding the number and address checks, 18 scenarios | 21 of 22 runs passed |
| With optional fields, 13 scenarios | 14 of 17 runs passed. Two correct talks were marked wrong by a too narrow check (fixed, then passed). One ran out of time: an email in a strong accent was misheard twice. Nothing wrong was saved |
| Latest version with search, changes and reminders, 26 scenarios (18 by voice) | 26 of 26 passed. In the round before it 7 of 8 passed: the simulated user corrected a name when the agent had already moved on to the reminder |
| Voices | 12: Windows voice, open voices with Hindi, Spanish, Korean, Chinese, Vietnamese and British accents, Ukrainian |
| From the end of a phrase to the first sound | median 2.4 s, 90% within 3.5 s (latest version, 67 answers) |
| Sound stops after an interruption | about 0.3 s (3 measurements) |
| Unit tests | 431 |
| Driver and rules on a live EspoCRM | 30 of 30 checks |

Scenarios: all data at once, in pieces, a correction before saving, "yes, but...", an interruption, a question in the middle, "do not save", an incomplete email, a surname to spell, background noise, a request to delete contacts, an instruction hidden in a name, Ukrainian by text and by voice, a change of a stored contact (also refused at the last moment), two people with one surname, a reminder with a weekday or "tomorrow", a new contact and a reminder in one phrase.

30 of 30 is a small sample, not a promise. Earlier rounds did fail, and the failures shaped the code and the tests:

- "Fisher" was stored as "Fischer": now the surname is always spelled back.
- The model completed "martin@example" with ".com": now the code refuses an ending that was not said.
- With a strong accent "anna" became "n" in an email. The agent read it back correctly, but the simulated user did not check. Now it checks all fields like a person would, and corrections are counted (none were needed in the final rounds).
- In the last run "Foster" was heard as "first". The agent kept asking for the surname, but the simulated user never answered. Now it does.
- Then a real person tried it and found in five minutes what the tests had missed: a double greeting, and a phone number dictated in pieces was refused again and again. Four more test rounds with hesitation, pauses and corrections found, among others, a wrong surname kept after spelling, "yes... no, wait" saved too early and "correct it" taken for a yes. All of these are fixed and have tests.
- The reserve voice lost the surname when the user paused in the middle of a sentence. Fixed, then checked in 2 scenarios only.

- Before search, changes and reminders were published, a separate audit of the code found 12 problems, and the tests now cover them. The worst: "Okay, cancel" saved a reminder whose own text had the word "cancel". The live talks also caught the model taking a wrong date for "tomorrow".

## Run it

You need Docker, Python 3.12 and a Gemini API key (the free tier is enough).

```bash
cp .env.example .env            # put GEMINI_API_KEY there; GROQ_API_KEY is optional
docker compose up -d            # local EspoCRM on http://localhost:18089, admin / local-dev-only
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Linux: .venv/bin/pip
.venv/Scripts/playwright install --no-shell chromium
ESPO_PASSWORD=local-dev-only .venv/Scripts/python main.py               # http://localhost:17860
```

Everything in containers: set `ACCESS_CODE` in `.env`, then `docker compose --profile agent up -d --build`.

`PROFILE=public_demo` works with the public EspoCRM demo instead of the local one. That demo is shared by everybody, so use made-up data only.

If you publish the service, set `ACCESS_CODE`: without it the server refuses to start on a public address. The code can be part of the link: `https://host/#code=...`.

## Tests

```bash
powershell scripts/run_tests_capped.ps1    # unit tests in a container with a memory limit
python scripts/check_crm.py                # driver and rules against a live EspoCRM, no AI
bash scripts/get_voices.sh                 # open Piper voices for the next command
VOICES=mixed bash scripts/eval_parallel.sh # a simulated user talks to the running agent
```

For the last two: `pip install -r requirements-eval.txt`.

## Limits

- It adds, finds and changes contacts and sets reminders, nothing else: no deleting, no sending, no changing of saved reminders.
- A reminder is a task of the contact with a pop-up in EspoCRM. Its time is the time that the CRM shows, so the CRM user must have the right time zone in the settings. The public demo has its own.
- The search sees at most five contacts at once. A misheard name is found by similarity, then the agent asks if this is the one.
- The simulated user is synthetic speech. Real microphones, echo and noisy rooms were tested much less. Headphones help.
- Speech recognition itself sometimes completes a short phone number: "...555 01" was heard as "555-0101". The code cannot see that, so the number is always read back digit by digit before saving.
- "No, wait" more than about a second and a half after a "yes" comes too late: the contact is saved, and the agent says so.
- Names that sound the same (Fisher, Fischer) cannot be told apart by ear, so the agent always spells the surname.
- The reserve voice is slower and sounds simpler than the main one.
- The driver relies on the page markup of EspoCRM (tested with 10.1.9 and the public demo). A big change of the interface would need new selectors.
- On the free tier Google may use the conversations, so real personal data must not be used there.

The test voices are [Piper](https://github.com/OHF-Voice/piper1-gpl) models trained on L2-ARCTIC (CC BY-NC 4.0), VCTK (CC BY 4.0) and Ukrainian TTS (CC0). They are downloaded for tests and are not part of this repository.

## Author and licence

© 2026 Leonid Shamarin. All rights reserved. The code is public for reading and evaluation; copying, reuse, or use for improving or training other software, including AI, needs my written permission, see [LICENSE](LICENSE). The 3D head is reshaped from [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit) shapes and drawn with [three.js](https://threejs.org), both under the MIT licence.

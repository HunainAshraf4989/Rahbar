# Rahbar web

The web player uses the published Supabase catalogue in course mode. The local
relay demo still works without cloud storage. See [publishing lessons](../../tools/LESSONS.md)
for the migration, bundle layout and import command.

## Run locally

From this directory with Node.js 22 installed:

```powershell
npm.cmd ci
npm.cmd run dev
```

Open the URL printed by Vite. It forwards HTTP and WebSocket requests under
`/dev` to `http://127.0.0.1:8000`. To use a different local address, set
`RAHBAR_WEB_API` before starting Vite.

Start the relay service from the repository root using
[the lecture API instructions](../../contracts/LECTURE_DEMO.md).
On Windows PowerShell, set `$env:PYTHONUTF8 = '1'` before preparing or serving
the UTF-8 lesson content, and set `$env:PYTHONPATH = 'app/server'` in the
same terminal. The prepared narration is stored in `.cache/relay-lecture`
at the repository root. Configure provider credentials through the backend's
existing settings.

If you received prepared audio from another machine and the service reports
`Prepared lesson is stale`, check the relay SVG line endings. The service hashes
the raw diagram bytes. A fresh Windows checkout created with
`git -c core.autocrlf=false clone <repo-url>` preserves the committed SVG bytes.

Open the relay lesson from **My Courses** and choose **Play lesson**.
Narration, submitted questions, and answers appear in the conversation.
Reconnect loads the saved position and waits for you to press play.

**Restart lesson** starts a fresh session and plays from the first segment.
After completing the lesson, **Replay last segment** is also available.

## Course tutor integration

The website uses the same lesson session, microphone input and audio player for
the Python course pipeline. Python owns transcription, retrieval, answering and
speech synthesis. The website adds no classification or answer-checking calls.

To enable course mode later, install `.[course]` in the
backend environment, then configure these values in the ignored repository `.env`:

```dotenv
RAHBAR_TUTOR_MODE=course
RAHBAR_QDRANT_URL=https://your-cluster.example
RAHBAR_QDRANT_API_KEY=your-server-key
CLOUDFLARE_ACCOUNT_ID=your-account-id
CLOUDFLARE_API_TOKEN=your-workers-ai-token
RAHBAR_RAG_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.6-flash
```

The course server uses Qdrant 1.20+ with BM25 scoring on canonical_text.
BGE-M3 runs on Cloudflare Workers AI. To use the pinned Space instead, set both
`RAHBAR_EMBEDDING_URL` and `RAHBAR_EMBEDDING_KEY`. No local passages or
retrieval manifest are needed. Existing Gemini and ElevenLabs settings supply answering and speech.
Omit `RAHBAR_RAG_MODELS` to use the default order shown above.
An explicit list limits failover to those models. Check availability and
limits for your own project in Google AI Studio.
No index is built or uploaded at website startup. Course mode fails startup if
its configuration is incomplete, rather than silently using the relay selector.
Use `RAHBAR_TUTOR_MODE=relay` for the local relay demo. `/health/live` reports `answer_mode`.

Lesson provenance comes from the prepared lesson and its retained source file,
including the exact source topics and source-file hash. Connection owners acquire
the Python lesson cache on entry and release it on disconnect. Shutdown drains
connections and the pipeline before closing the index and shared HTTP client.

Conversation is held only in process memory, separate from the saved lesson
cursor. Up to four complete question and reply pairs are included in each turn,
within an 8 KB text budget. A reply becomes confirmed context only after matching
playback-started and playback-ended acknowledgements. Failed, cancelled and
interrupted replies are excluded. The original question remains pending across
confirmed clarification replies until a non-clarification reply completes.

Clarification waits for the student to reply in the chat, including after a
reconnect. Other responses offer **Continue lesson** when playback finishes.
History survives a short reconnect to the same session, expires after 30 minutes
of inactivity, and is cleared on server shutdown. At most 256 conversations are
retained; idle sessions may be evicted earlier under capacity pressure.
This does not change WhatsApp history or create database tables.

The existing answering call selects `response_language` in its internal
`Decision`/`FinalDecision` JSON. Pure English questions receive English replies.
Urdu, Roman Urdu and mixed questions receive Urdu-script explanations with English
technical terms. Clarification selections retain the language of the resolved
original question; a new English question can switch back to English. This adds
no classification call. Reply scripts are validated, fixed refusals follow the
selected language, and speech synthesis uses the generated reply's locale.

## Production build check

```powershell
npm.cmd test
npm.cmd run build
npm.cmd run preview
```

The player tests use mocked browser APIs to check speech during audio loading,
late narration events, and pause handling without calling speech providers.

The preview uses the same local API proxy. The build and locally served VAD
runtime files are written to the ignored `.cache` directory.

## Platform preview

The dashboard requires an authenticated account. The lesson quiz list opens
each quiz separately. Quiz results and practice progress use browser session
storage for now.

For accounts, install `app/server/requirements-platform.txt` in the server
environment and use the additive `rahbar.platform_api:create_platform_app`
Uvicorn factory. Set `RAHBAR_DATABASE_URL` in the ignored repository-root
`.env.local` to a PostgreSQL database with the Rahbar schema applied. Set
`RAHBAR_WEB_ORIGIN` to the exact frontend origin if it differs from
`http://127.0.0.1:4173`. The auth module uses scrypt, revocable HTTP-only
cookies, origin checks, and local rate limits. Review email verification,
password recovery, shared throttling, and the deployment password blocklist
before opening the service to external users.

Use the chat composer to type a question or select its microphone to ask aloud.
The microphone pauses narration, and a short pause sends the recording through
the existing speech pipeline. The composer shows when the microphone is
listening, when it detects speech, and when the tutor is preparing a reply.
After the reply, choose **Continue lesson** to resume from the existing cursor.
Advancement to the next segment requires backend support.

Select the username in the sidebar to open profile settings. Changing a password
requires the current password and revokes previous sessions. New passwords need
eight or more characters, an uppercase letter, and a special character.

Drag the diagram or use the rotation buttons while the tutor speaks. Each
rendered angle uses its matching outline, so a part is highlighted only when
visible from that angle.

### Account security and deployment

Account mutations require the configured exact Origin and JSON (except logout), with a 4 KiB actual-body limit and a ten-second upload deadline. Sensitive responses use no-store. Account cookies are HttpOnly, SameSite=Strict, and Secure when RAHBAR_WEB_ORIGIN uses HTTPS. The API adds nosniff, frame denial, referrer policy and HTTPS-only HSTS. Vite development/preview adds the corresponding browser headers; the production static host must configure these headers itself, including a tested Content-Security-Policy for the microphone worklet/WASM and WebSocket origins.

Production follow-ups: terminate HTTPS at the trusted proxy, preserve Origin, restrict trusted forwarded IPs, and replace the in-process throttle with a shared limiter before multiple workers/replicas. Email/phone ownership verification, secure account recovery and MFA are not implemented. Signup phone matching is not proof of ownership. The existing product policy remains eight characters plus uppercase and special character; it is not a claim of full OWASP/NIST password-policy compliance. No passwords or session tokens belong in client storage or logs.

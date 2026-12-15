import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  AudioLines,
  BookOpen,
  ChevronRight,
  CircleCheck,
  ClipboardCheck,
  Languages,
  LayoutDashboard,
  LoaderCircle,
  LogIn,
  LogOut,
  Menu,
  Mic,
  Pause,
  Play,
  RotateCcw,
  Square,
  TriangleAlert,
  UserRound,
} from "lucide-react";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-sans/700.css";
import { MotionConfig, motion } from "motion/react";
import "@fontsource/noto-naskh-arabic/400.css";
import "@fontsource/noto-naskh-arabic/700.css";
import { clearLessonData, labels, useCatalog, type Entry } from "./catalog";
import { Diagram } from "./Diagram";
import { Platform } from "./Platform";
import { BookWelcome } from "./BookWelcome";
import { AccountSettings } from "./AccountSettings";
import type { Account } from "./api/contracts.generated";
import { copy } from "./copy";
import type { Language } from "./copy";
import {
  canAskText,
  initialPlayerState,
  maxQuestionLength,
  RelayPlayer,
} from "./relay";
import "./styles.css";

function MixedText({ text }: { text: string }) {
  const hasUrdu = /[\u0600-\u06ff]/.test(text);
  return (
    <p
      className="mixed-text"
      lang={hasUrdu ? "ur" : "en"}
      dir={hasUrdu ? "rtl" : "ltr"}
    >
      {text.split(/([A-Za-z0-9]+(?:[-' ][A-Za-z0-9]+)*)/).map((part, index) =>
        index % 2 ? (
          <bdi lang="en" dir="ltr" key={index}>
            {part}
          </bdi>
        ) : (
          part
        ),
      )}
    </p>
  );
}

function LessonLoader({ ur }: { ur: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return <dialog className="lesson-loader" ref={ref} aria-labelledby="loading-title"
    onCancel={() => location.replace("#course")}>
    <span className="loading-mark"><AudioLines size={32} aria-hidden="true"/></span>
    <strong id="loading-title" role="status">{ur ? "سبق تیار ہو رہا ہے…" : "Preparing your lesson…"}</strong>
    <a href="#course">{ur ? "کورسز پر واپس جائیں" : "Back to courses"}</a>
  </dialog>;
}

function Course({ language, selected }: { language: Language; selected?: string }) {
  const { items, failed } = useCatalog(selected === undefined, true, selected);
  const ur = language === "ur";
  const t = copy[language];
  const Forward = ur ? ArrowLeft : ArrowRight;
  const item = selected !== undefined && items?.find(row => !selected || row.id === selected);
  if (item) return <Lesson key={item.id} language={language} item={item} />;
  if (selected !== undefined && !items && !failed) return <LessonLoader ur={ur}/>;
  const unavailable = selected !== undefined && items;
  return (
    <main className="shell course-page" id="main">
      <div className="page-heading">
        <h1>{ur ? "میرے کورسز" : "My Courses"}</h1>
        {unavailable ? <p role="alert">{ur ? "سبق دستیاب نہیں ہے۔" : "Lesson unavailable."} <a href="#course">{t.back}</a></p>
          : failed && !items ? <p role="alert">{ur ? "اسباق لوڈ نہیں ہو سکے۔" : "Couldn’t load lessons."} <button className="button secondary" onClick={() => location.reload()}>{t.reconnect}</button></p>
          : !items ? <p role="status">{ur ? "اسباق لوڈ ہو رہے ہیں…" : "Loading lessons…"}</p>
          : !items.length && <p>{ur ? "ابھی کوئی سبق شائع نہیں ہوا۔" : "No lessons published yet."}</p>}
      </div>
      {items?.map((row, index) => {
        const text = labels(row, language);
        return <section key={row.id} className="course-section">
          {items[index - 1]?.course_id !== row.course_id && <h2><BookOpen size={20} aria-hidden="true" />{text.course}</h2>}
          <article className="course-card">
            <div className="course-copy">
              <div className="lesson-kind"><AudioLines size={19} aria-hidden="true" />{t.voice}</div>
              <h2>{text.title}</h2>
              {text.description && <p>{text.description}</p>}
              <a href={"#lesson/" + row.id} className="button primary">
                {t.open}<Forward size={18} aria-hidden="true" />
              </a>
            </div>
            <div className="course-art">
              <img loading="lazy" src={"/dev/lecture/preview?lesson=" + row.id} alt=""
                onError={event => { event.currentTarget.hidden = true; }} />
            </div>
          </article>
        </section>;
      })}
    </main>
  );
}

function Lesson({ language, item }: { language: Language; item: Entry }) {
  const text = labels(item, language);
  useEffect(() => { document.title = text.title + " · " + copy[language].brand; }, [text.title, language]);
  const t = copy[language];
  const [state, setState] = useState(initialPlayerState);
  const [decodedAsset, setDecodedAsset] = useState<typeof state.asset>();
  const [question, setQuestion] = useState("");
  const player = useRef<RelayPlayer | null>(null);
  const thread = useRef<HTMLDivElement>(null);
  const followThread = useRef(true);
  const Back = language === "ur" ? ArrowRight : ArrowLeft;
  const Forward = language === "ur" ? ArrowLeft : ArrowRight;

  useEffect(() => {
    const client = new RelayPlayer(setState, item.id);
    player.current = client;
    void client.connect();
    return () => {
      player.current = null;
      client.close();
    };
  }, [item.id, item.course_id]);

  const { lesson, phase, session, active, messages } = state;
  const activeId = phase === "lesson" ? active?.sentence_id : undefined;
  const total = lesson?.sentences.length ?? 0;
  const current =
    (lesson?.sentences.findIndex((item) => item.sentence_id === activeId) ??
      -1) + 1;
  const completed =
    phase === "complete"
      ? total
      : Math.max(
          state.completed ?? 0,
          (lesson?.sentences.findIndex(
            (item) =>
              item.sentence_id === session?.cursor.last_completed_sentence_id,
          ) ?? -1) + 1,
        );
  const position = current || Math.min(completed + 1, total);
  useEffect(() => {
    if (!lesson || !session) return;
    sessionStorage.setItem("rahbar.lesson.last", item.id);
    const previous = Number(
      sessionStorage.getItem("rahbar.lesson." + item.id + ".progress") ?? 0,
    );
    sessionStorage.setItem(
      "rahbar.lesson." + item.id + ".progress",
      String(Math.max(previous, completed)),
    );
  }, [completed, lesson, session, item.id]);
  const isPlaying = [
    "lesson",
    "answer",
    "loading",
    "listening",
    "thinking",
  ].includes(phase);
  const opening = phase === "connecting" || (phase !== "disconnected" && state.asset !== decodedAsset);
  const isComplete = phase === "complete";
  const canPlay = isPlaying || (!state.awaitingClarification && (phase === "ready" || isComplete));
  const PlayIcon = isPlaying ? Pause : isComplete ? RotateCcw : Play;
  const canContinue = phase === "ready" && state.waitingToContinue;
  const controlLabel = isPlaying
    ? t.pause
    : isComplete
      ? t.restart
      : canContinue
        ? t.continueLesson
        : completed
          ? t.resume
          : t.play;
  const ur = language === "ur";
  const listening = state.microphone !== "off" || phase === "listening";
  const processing = phase === "thinking";
  const voiceLabel = listening
    ? ur
      ? "ریکارڈنگ منسوخ کریں"
      : "Cancel recording"
    : ur
      ? "بول کر سوال پوچھیں"
      : "Ask by voice";
  const activity = processing
    ? ur
      ? "جواب تیار ہو رہا ہے…"
      : "Preparing a response…"
    : state.microphone === "starting"
      ? ur
        ? "مائیک شروع ہو رہا ہے…"
        : "Starting microphone…"
      : phase === "listening"
        ? ur
          ? "وقفہ دیں یا بھیجنے کا بٹن دبائیں"
          : "Listening. Pause or tap send."
        : listening
          ? ur
            ? "اب بولیں"
            : "Listening · speak now"
          : "";
  const ActivityIcon =
    processing || state.microphone === "starting" ? LoaderCircle : AudioLines;
  const connectionIssue =
    state.issue === "connection" || state.issue === "preparation";

  useEffect(() => {
    const log = thread.current;
    if (log && (followThread.current || messages.length === 0)) {
      log.scrollTop = log.scrollHeight;
    }
  }, [messages]);

  return (
    <main className="shell lesson-page" id="main">
      {opening && <LessonLoader ur={ur}/>}
      <nav className="breadcrumb" aria-label={t.courses}>
        <a href="#course" aria-label={t.back}>
          <Back size={16} aria-hidden="true" />
          {text.course}
        </a>
        <ChevronRight
          size={14}
          className="breadcrumb-chevron"
          aria-hidden="true"
        />
        <span>{text.title}</span>
      </nav>
      <div className="lesson-heading page-heading">
        <div>
          <h1>{text.title}</h1>
          {text.description && <p>{text.description}</p>}
        </div>
        <span className="draft">{t.draft}</span>
      </div>

      {state.issue && connectionIssue && (
        <div className="notice" role="alert">
          <TriangleAlert size={19} aria-hidden="true" />
          <span>{t.issues[state.issue]}</span>
          {phase === "disconnected" && (
            <button
              className="button secondary"
              onClick={() => void player.current?.connect()}
            >
              {t.reconnect}
            </button>
          )}
        </div>
      )}

      <div className="lesson-grid">
        <Diagram
          loading={phase === "connecting"}
          explore={phase === "ready" || isComplete}
          onDecoded={setDecodedAsset}
          asset={state.asset}
          active={active?.visual_target}
          language={language}
        />
        <section className="panel tutor-chat" aria-labelledby="chat-title">
          <div className="panel-heading">
            <h2 id="chat-title">
              <span className="tutor-mark">
                <AudioLines size={17} aria-hidden="true" />
              </span>
              {t.chat}
            </h2>
            {!activity && !isComplete && (
              <span className="player-status" role="status" data-phase={phase}>
                <span className="status-dot" />
                {state.awaitingClarification && phase === "ready"
                  ? language === "ur" ? "آپ کے جواب کا انتظار ہے" : "Waiting for your reply"
                  : t.status[phase]}
              </span>
            )}
          </div>

          <div
            className="chat-thread"
            role="log"
            aria-labelledby="chat-title"
            tabIndex={0}
            ref={thread}
            onScroll={(event) => {
              const log = event.currentTarget;
              followThread.current =
                log.scrollHeight - log.scrollTop - log.clientHeight < 64;
            }}
          >
            {messages.length === 0 ? (
              <div className="chat-empty">
                <span className="chat-empty-icon">
                  <AudioLines size={23} aria-hidden="true" />
                </span>
                <p>{phase === "connecting" || phase === "loading" || phase === "disconnected" ? t.status[phase] : t.chatEmpty}</p>
              </div>
            ) : (
              <ol className="chat-messages">
                {messages.map((message) => (
                  <li
                    key={message.id}
                    data-kind={message.kind}
                    aria-current={
                      message.id === state.playingMessageId ? "true" : undefined
                    }
                  >
                    <span className="message-label">
                      {message.kind === "question"
                        ? t.yourQuestion
                        : message.kind === "answer"
                          ? t.tutorAnswer
                          : t.lessonMessage}
                      {message.id === state.playingMessageId && (
                        <AudioLines size={14} aria-hidden="true" />
                      )}
                    </span>
                    <div className="message-bubble">
                      <MixedText text={message.text} />
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>

          <div className="chat-footer">
            {total > 0 && !isComplete && (
              <div className="progress-row">
                <progress
                  value={completed}
                  max={total}
                  aria-label={t.progress}
                />
                <span>
                  {t.position} <bdi>{position}</bdi> {t.of} <bdi>{total}</bdi>
                </span>
              </div>
            )}
            <div className="chat-actions">
              {isComplete && !listening && <div className="lesson-finish">
                <span><CircleCheck size={21} aria-hidden="true"/>
                  {ur ? "سبق مکمل" : "Lesson complete"}</span>
                <a className="button lesson-quiz" href={"#quiz/" + item.id}>
                  {ur ? "کوئز شروع کریں" : "Start quiz"}
                  <Forward size={17} aria-hidden="true"/>
                </a>
              </div>}
              <div className="chat-playback" aria-label={t.voice} role="group">
                <button
                  className={
                    canContinue ? "button primary" : "button chat-play"
                  }
                  disabled={!canPlay || listening}
                  onClick={() => {
                    if (isPlaying) {
                      player.current?.pause();
                    } else if (isComplete)
                      void player.current?.connect("restart");
                    else player.current?.play();
                  }}
                >
                  <PlayIcon size={17} aria-hidden="true" />
                  {controlLabel}
                </button>
                {!isComplete && <button
                  className="button chat-restart"
                  disabled={!canPlay || listening || processing}
                  aria-label={t.restart}
                  title={t.restart}
                  onClick={() => void player.current?.connect("restart")}
                >
                  <RotateCcw size={17} aria-hidden="true" />
                </button>}
                {isComplete && <button className="button repeat-part" disabled={listening}
                  onClick={() => player.current?.play()}>{t.repeat}</button>}
              </div>
            </div>
            <div
              className="composer-activity"
              data-active={!!activity}
              role="status"
              aria-atomic="true"
            >
              {activity && (
                <>
                  <ActivityIcon
                    size={17}
                    aria-hidden="true"
                    className={
                      processing || state.microphone === "starting"
                        ? "spinner"
                        : "voice-pulse"
                    }
                  />
                  {activity}
                </>
              )}
            </div>
            {state.issue && !connectionIssue && (
              <div className="notice composer-notice" role="alert">
                <TriangleAlert size={16} aria-hidden="true" />
                <span>{t.issues[state.issue]}</span>
              </div>
            )}
            <form
              className="lesson-composer"
              onSubmit={(event) => {
                event.preventDefault();
                if (listening) {
                  player.current?.sendVoice();
                  return;
                }
                if (player.current?.askText(question)) {
                  followThread.current = true;
                  setQuestion("");
                }
              }}
            >
              <input
                aria-label={t.ask}
                readOnly={listening}
                placeholder={listening ? (ur ? "بولیں یا آواز بھیجیں" : "Speak or send your recording") :
                  (ur ? "اپنا سوال لکھیں…" : "Write a question…")}
                dir="auto"
                maxLength={maxQuestionLength}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
              />
              <button
                type="button"
                className="button composer-mic"
                aria-label={voiceLabel}
                title={voiceLabel}
                aria-pressed={listening}
                disabled={!listening && !canAskText(phase)}
                onClick={() => {
                  followThread.current = true;
                  if (!listening && phase === "lesson") player.current?.pause();
                  void player.current?.toggleMic(true);
                }}
              >
                {listening ? (
                  <Square size={17} aria-hidden="true" />
                ) : (
                  <Mic size={19} aria-hidden="true" />
                )}
              </button>
              <button
                className="button primary composer-send"
                aria-label={listening ? (ur ? "آواز بھیجیں" : "Send voice question") : t.send}
                title={listening ? (ur ? "آواز بھیجیں" : "Send voice question") : t.send}
                disabled={listening ? !state.canSendVoice : !canAskText(phase) || !question.trim()}
              >
                <ArrowUp size={20} aria-hidden="true" />
              </button>
            </form>
          </div>
        </section>
      </div>
    </main>
  );
}

function App() {
  const [language, setLanguage] = useState<Language>(() =>
    localStorage.getItem("rahbar.language") === "ur" ? "ur" : "en",
  );
  const [route, setRoute] = useState(location.hash);
  const [account, setAccount] = useState<Account | null>(null);
  const [checkingAccount, setCheckingAccount] = useState(true);
  const [checkedRoute, setCheckedRoute] = useState<string>();
  const [accountUnavailable, setAccountUnavailable] = useState(false);
  const [sessionCheck, setSessionCheck] = useState(0);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutFailed, setLogoutFailed] = useState(false);
  const [expanded, setExpanded] = useState(
    () => !matchMedia("(max-width: 720px)").matches,
  );
  useEffect(() => {
    const mobile = matchMedia("(max-width: 720px)");
    const resize = () => setExpanded(!mobile.matches);
    mobile.addEventListener("change", resize);
    return () => mobile.removeEventListener("change", resize);
  }, []);
  const isLesson = route === "#lesson" || route.startsWith("#lesson/");
  const platform =
    (route === "#quiz" || route.startsWith("#practice/"))
      ? "quizzes"
      : route.startsWith("#viva/") ? "viva" : route.startsWith("#quiz/")
        ? "quiz"
        : route === "#dashboard"
          ? "dashboard"
          : route === "#login"
            ? "login"
            : route === "#signup"
              ? "signup"
              : null;
  const auth = platform === "login" || platform === "signup";
  const profile = route === "#profile";
  const guideSection = ["#welcome-content", "#about-rahbar", "#how-it-works", "#guide-faq"].includes(route);
  const protectedPage = !auth && !!route && route !== "#welcome" && !guideSection;
  const t = copy[language];
  const ur = language === "ur";
  const links = [
    {
      path: "#dashboard",
      label: ur ? "ڈیش بورڈ" : "Dashboard",
      icon: LayoutDashboard,
    },
    {
      path: "#course",
      label: ur ? "میرے کورسز" : "My Courses",
      icon: BookOpen,
    },
    {
      path: "#quiz",
      label: ur ? "کوئز اور زبانی جائزہ" : "Quiz & viva",
      icon: ClipboardCheck,
    },
  ];
  const selectedRoute =
    platform === "quizzes" || platform === "quiz" || platform === "viva" ? "#quiz" : platform || profile ? route : "#course";

  useEffect(() => {
    if (!protectedPage) {
      setCheckedRoute(undefined);
      return;
    }
    const controller = new AbortController();
    setCheckingAccount(true);
    setAccountUnavailable(false);
    void fetch("/api/v1/me", { signal: controller.signal, cache: "no-store" })
      .then(async (response) => {
        if (response.status === 401) {
          if (!controller.signal.aborted) {
            clearLessonData();
            setAccount(null);
          }
          return;
        }
        if (!response.ok) throw new Error("Account service unavailable");
        const verified = (await response.json()) as Account;
        if (!controller.signal.aborted) setAccount(verified);
      })
      .catch(() => {
        if (!controller.signal.aborted) setAccountUnavailable(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCheckedRoute(route);
          setCheckingAccount(false);
        }
      });
    return () => controller.abort();
  }, [route, sessionCheck, protectedPage]);

  useEffect(() => {
    if (!protectedPage) return;
    const check = () => {
      if (document.hidden) return;
      void fetch("/api/v1/me", {cache: "no-store"}).then(response => {
        if (response.status === 401) {
          clearLessonData();
          setAccount(null);
          location.replace("#login");
        }
      }).catch(() => {});
    };
    const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("rahbar.auth") : null;
    if (channel) channel.onmessage = event => {
      if (event.data !== "logout") return;
      clearLessonData();
      setAccount(null);
      location.replace("#login");
    };
    const timer = window.setInterval(check, 30000);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("pageshow", check);
    return () => {
      channel?.close();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("pageshow", check);
    };
  }, [protectedPage]);

  useEffect(() => {
    if (
      checkedRoute === route &&
      !checkingAccount &&
      !accountUnavailable &&
      protectedPage &&
      !account
    )
      location.replace("#login");
  }, [
    account,
    accountUnavailable,
    checkedRoute,
    checkingAccount,
    protectedPage,
    route,
  ]);

  async function logout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutFailed(false);
    try {
      const response = await fetch("/api/v1/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("Logout failed");
      if (typeof BroadcastChannel === "function") {
        const channel = new BroadcastChannel("rahbar.auth");
        channel.postMessage("logout");
        channel.close();
      }
      for (const key of [
        "rahbar.preview.account",
        "rahbar.preview.quizScore",
        "rahbar.preview.lessonProgress",
        "rahbar.relay.session",
      ])
        sessionStorage.removeItem(key);
      clearLessonData();
      setAccount(null);
      location.replace("#login");
    } catch {
      setLogoutFailed(true);
    } finally {
      setLoggingOut(false);
    }
  }

  useEffect(() => {
    const navigate = () => {
      setRoute(location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "ur" ? "rtl" : "ltr";
    localStorage.setItem("rahbar.language", language);
  }, [language]);

  useEffect(() => {
    const heading = document.querySelector("main h1");
    document.title = (heading?.textContent ?? t.courses) + " · " + t.brand;
  }, [route, t, checkingAccount, checkedRoute]);

  useEffect(() => {
    if (guideSection) {
      const section = document.getElementById(route.slice(1));
      section?.focus({preventScroll: true});
      section?.scrollIntoView({block: "start"});
      return;
    }
    const heading = document.querySelector("main h1");
    if (
      heading instanceof HTMLElement &&
      !heading.contains(document.activeElement)
    ) {
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
    }
  }, [route, guideSection]);

  const brand = (
    <a href="#course" className="brand">
      <span className="brand-mark">
        <AudioLines size={21} aria-hidden="true" />
      </span>
      {t.brand}
    </a>
  );
  const languageButton = (
    <button
      className="language button secondary"
      onClick={() => setLanguage(ur ? "en" : "ur")}
    >
      <Languages size={17} aria-hidden="true" />
      <span lang={ur ? "en" : "ur"}>{t.alternate}</span>
    </button>
  );
  const navLink = ({ path, label, icon: Icon }: (typeof links)[number]) => (
    <a
      key={path}
      href={path}
      aria-label={label}
      title={label}
      onClick={() => {
        if (matchMedia("(max-width: 720px)").matches) setExpanded(false);
      }}
      aria-current={selectedRoute === path ? "page" : undefined}
    >
      <Icon size={19} aria-hidden="true" />
      <span>{label}</span>
    </a>
  );
  const nav = (
    <nav className="sidebar-nav" aria-label={ur ? "صفحے" : "Main navigation"}>
      {links.map(navLink)}
    </nav>
  );

  if (!protectedPage)
    return (
      <BookWelcome
        language={language}
        page={auth ? platform : null}
        languageButton={languageButton}
        onAccount={setAccount}
      />
    );

  if (checkedRoute !== route || checkingAccount || !account) {
    if (isLesson && !accountUnavailable && (checkedRoute !== route || checkingAccount)) return <LessonLoader ur={ur}/>;
    return <main className="shell platform-page" id="main" role="status">
      {accountUnavailable ? <button className="button secondary" onClick={() => setSessionCheck(n => n + 1)}>
        {ur ? "دوبارہ کوشش کریں" : "Retry sign-in check"}</button>
        : ur ? "اکاؤنٹ چیک ہو رہا ہے…" : "Checking your account…"}
    </main>;
  }

  const accountLabel =
    account?.full_name ?? account?.email.split("@")[0] ?? (ur ? "لاگ ان" : "Log in");
  return (
    <div className="workspace-layout" data-expanded={expanded}>
      <aside className="sidebar">
        <div className="sidebar-top">
          {brand}
          <button
            className="sidebar-toggle"
            type="button"
            aria-expanded={expanded}
            aria-label={
              expanded
                ? ur
                  ? "مینو سمیٹیں"
                  : "Collapse navigation"
                : ur
                  ? "مینو کھولیں"
                  : "Expand navigation"
            }
            onClick={() => setExpanded((value) => !value)}
          >
            <Menu size={22} aria-hidden="true" />
          </button>
        </div>
        {nav}
        <div className="sidebar-footer">
          <a
            className="account-link"
            href={account ? "#profile" : "#login"}
            aria-label={account?.email ?? accountLabel}
            title={account?.email ?? accountLabel}
          >
            {account ? (
              <UserRound size={19} aria-hidden="true" />
            ) : (
              <LogIn size={19} aria-hidden="true" />
            )}
            <span dir="auto">{accountLabel}</span>
          </a>
          {account && (
            <button
              className="logout-icon"
              type="button"
              disabled={loggingOut}
              aria-label={ur ? "لاگ آؤٹ" : "Log out"}
              title={ur ? "لاگ آؤٹ" : "Log out"}
              onClick={() => void logout()}
            >
              <LogOut size={19} aria-hidden="true" />
            </button>
          )}
        </div>
      </aside>
      <div className="workspace-content">
        <header className="workspace-tools">
          <span className="workspace-context">
            {ur ? "سیکھنے کی جگہ" : "Learning workspace"}
          </span>
          {languageButton}
        </header>
        {logoutFailed && (
          <p className="shell notice" role="alert">
            {ur
              ? "لاگ آؤٹ نہیں ہو سکا۔ دوبارہ کوشش کریں۔"
              : "Could not log out. Please try again."}
          </p>
        )}
        {profile && account ? (
          <AccountSettings
            account={account}
            language={language}
            onExpired={() => {
              setAccount(null);
              location.replace("#login");
            }}
          />
        ) : isLesson ? (
          <Course key={route} language={language} selected={route.slice(8)} />
        ) : (
          <motion.div
            key={route}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22 }}
          >
            {platform ? (
              <Platform
                key={platform}
                page={platform}
                language={language}
                onAccount={setAccount}
              />
            ) : (
              <Course language={language} />
            )}
          </motion.div>
        )}
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <MotionConfig reducedMotion="user">
    <App />
  </MotionConfig>,
);

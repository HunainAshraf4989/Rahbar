import { useEffect, useRef, useState } from "react";
import type { MouseEvent, ReactNode } from "react";
import { ArrowRight, ArrowLeft, AudioLines, X } from "lucide-react";
import { Platform } from "./Platform";
import type { Language } from "./copy";
import type { Account } from "./api/contracts.generated";
import { WelcomeGuide } from "./WelcomeGuide";
import "./welcome.css";

export function BookWelcome({
  language,
  page,
  languageButton,
  onAccount,
}: {
  language: Language;
  page: "login" | "signup" | null;
  languageButton: ReactNode;
  onAccount: (account: Account | null) => void;
}) {
  const ur = language === "ur";
  const t = (en: string, translated: string) => (ur ? translated : en);
  const [revealing, setRevealing] = useState(false);
  const overlay = useRef<HTMLElement | null>(null);
  const [lifting, setLifting] = useState(false);
  const flight = useRef<Animation | null>(null);
  useEffect(() => {
    if (!page) setRevealing(false);
    document.title = page === "signup" ? "Sign up | Rahbar" : page === "login" ? "Log in | Rahbar" : "Rahbar | Your learning companion";
    const heading = document.querySelector<HTMLElement>(".welcome h1");
    if (heading) { heading.tabIndex = -1; heading.focus({ preventScroll: true }); }
  }, [page]);
  useEffect(
    () => () => {
      flight.current?.cancel();
      overlay.current?.remove();
    },
    [],
  );
  async function openBook(event: MouseEvent<HTMLAnchorElement>) {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    )
      return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    event.preventDefault();
    if (lifting) return;
    const book = document.querySelector<HTMLElement>(".closed-book");
    if (!book) {
      location.hash = "signup";
      return;
    }
    setLifting(true);
    // Measure before perspective and rotation change the visible bounds.
    const stage = book.parentElement!.getBoundingClientRect();
    const { width, height, transform } = getComputedStyle(book);
    const w = parseFloat(width);
    const h = parseFloat(height);
    const x = stage.left + stage.width / 2;
    const y = stage.top + stage.height / 2;
    const lifted = "translateY(-18px) scale(1.06)";
    const clone = book.cloneNode(true) as HTMLElement;
    clone.removeAttribute("href");
    clone.removeAttribute("aria-label");
    clone.setAttribute("aria-hidden", "true");
    clone.classList.add("book-flight");
    Object.assign(clone.style, {
      position: "fixed",
      left: x - w / 2 + "px",
      top: y - h / 2 + "px",
      width,
      height,
      transform: `perspective(1600px) ${transform}`,
      margin: "0",
      zIndex: "100",
      pointerEvents: "none",
      transition: "none",
    });
    document.body.appendChild(clone);
    overlay.current = clone;
    book.style.visibility = "hidden";
    try {
      flight.current = clone.animate(
        [{ transform: clone.style.transform }, { transform: lifted }],
        {
          duration: 300,
          easing: "cubic-bezier(.22,.7,.22,1)",
          fill: "forwards",
        },
      );
      await flight.current.finished;
      setRevealing(true);
      location.hash = "signup";
      let target: HTMLElement | null = null;
      for (let frame = 0; frame < 20 && !target; frame++) {
        await new Promise<void>((resolve) =>
          requestAnimationFrame(() => resolve()),
        );
        target = document.querySelector<HTMLElement>(".book-form-page");
      }
      if (!target) return;
      const rect = target.getBoundingClientRect();
      const scale = Math.min(rect.width / w, rect.height / h);
      const dx = (ur ? rect.right - w * scale / 2 : rect.left + w * scale / 2) - x;
      const dy = rect.top + rect.height / 2 - y;
      const destination = `translate(${dx}px, ${dy}px) scale(${scale})`;
      flight.current = clone.animate(
        [
          { transform: lifted },
          { transform: destination },
        ],
        {
          duration: 300,
          easing: "cubic-bezier(.22,.7,.22,1)",
          fill: "forwards",
        },
      );
      await flight.current.finished;
      const cover = clone.querySelector<HTMLElement>(".book-cover");
      const pages = clone.querySelector<HTMLElement>(".book-pages");
      const ribbon = clone.querySelector<HTMLElement>(".book-ribbon");
      if (pages) pages.style.opacity = "0";
      if (ribbon) ribbon.style.opacity = "0";
      if (cover) {
        cover.style.transformOrigin = ur ? "right center" : "left center";
        cover.style.backfaceVisibility = "hidden";
        flight.current = cover.animate(
          [
            { transform: "rotateY(0)" },
            { transform: ur ? "rotateY(180deg)" : "rotateY(-180deg)" },
          ],
          {
            duration: 760,
            easing: "cubic-bezier(.4,.05,.2,1)",
            fill: "forwards",
          },
        );
        await flight.current.finished;
      }
    } catch {
      /* Navigation cancels an in-flight cover. */
    } finally {
      clone.remove();
      overlay.current = null;
      book.style.visibility = "";
      setLifting(false);
    }
  }
  const Forward = ur ? ArrowLeft : ArrowRight;
  return (
    <>
    <div className="welcome" data-lifting={lifting} data-revealing={revealing}>
      <a className="welcome-skip" href="#welcome-content">{t("Skip to content", "مواد پر جائیں")}</a>
      <header className="welcome-header">
        <a href="#welcome" className="brand">
          <span className="brand-mark">
            <AudioLines size={22} aria-hidden="true" />
          </span>
          Rahbar
        </a>
        <div className="welcome-header-actions">
          {languageButton}
          <a href="#login" className="welcome-login">
            {t("Log in", "لاگ ان")}
            <Forward size={16} aria-hidden="true" />
          </a>
        </div>
      </header>
      {!page ? (
        <main className="welcome-stage" id="main">
          <section className="welcome-intro" id="welcome-content" tabIndex={-1}>
            <p className="welcome-eyebrow">
              {t("Your curiosity. A clear direction.", "اگلے قدم کے لیے آپ کا رہنما")}
            </p>
            <h1>
              {t(
                "From “how?” to “I understand.”",
                "ہر سوال سے سمجھنے کی طرف۔",
              )}
            </h1>
            <p className="welcome-description">
              {t(
                "See how it works. Ask why it matters. Learn practical skills with a voice tutor that speaks your language.",
                "تصویری اسباق سے سیکھیں، اردو یا انگریزی میں سوال پوچھیں، اور رہبر کے ساتھ اگلا قدم اٹھائیں۔",
              )}
            </p>
            <a href="#signup" className="welcome-cta" onClick={openBook}>
              {t("Begin your journey", "اپنا اگلا باب کھولیں")}
              <Forward size={20} aria-hidden="true" />
            </a>
          </section>
          <div className="closed-book-stage">
            <a
              className="closed-book"
              onClick={openBook}
              href="#signup"
              aria-label={t(
                "Open Rahbar, create an account",
                "رہبر کھولیں، اکاؤنٹ بنائیں",
              )}
            >
              <span className="book-pages" aria-hidden="true" />
              <span className="book-cover">
                <svg className="cover-tooling" viewBox="0 0 300 420" aria-hidden="true">
                  <path d="M40 22H260Q260 40 278 40V380Q260 380 260 398H40Q40 380 22 380V40Q40 40 40 22Z" />
                  <path d="M47 30H253Q253 47 270 47V373Q253 373 253 390H47Q47 373 30 373V47Q47 47 47 30Z" />
                  <path d="M100 142Q125 142 150 119Q175 142 200 142M115 142Q139 142 150 132Q161 142 185 142M100 274Q125 274 150 297Q175 274 200 274M115 274Q139 274 150 284Q161 274 185 274" />
                  <path d="M150 103L154 110L150 117L146 110ZM150 299L154 306L150 313L146 306Z" />
                </svg>
                <strong>Rahbar</strong>
              </span>
              <span className="book-ribbon" aria-hidden="true" />
            </a>
          </div>
        </main>
      ) : (
        <div className="open-book-stage">
          <div className="open-book">
            <section
              className="book-inside"
              aria-label={t("Welcome to Rahbar", "رہبر میں خوش آمدید")}
            >
              <span className="book-section-label">
                {t("Your learning companion", "سیکھنے میں آپ کا ساتھی")}
              </span>
              <div>
                <AudioLines size={34} aria-hidden="true" />
                <h2>
                  {t(
                    "Every question opens a new possibility.",
                    "ہر سوال، ایک نیا امکان۔",
                  )}
                </h2>
                <p>
                  {t(
                    "Your Urdu–English voice tutor. Here to help you understand, one lesson at a time.",
                    "آپ کا اردو اور انگریزی صوتی استاد۔ ہر سبق کے ساتھ بہتر سمجھنے میں مددگار۔",
                  )}
                </p>
              </div>
            </section>
            <section
              className="book-form-page"
              id="welcome-content"
              tabIndex={-1}
              aria-label={t("Your account", "آپ کا اکاؤنٹ")}
            >
              <a
                className="book-close"
                href="#welcome"
                aria-label={t("Close book", "کتاب بند کریں")}
              >
                <X size={20} />
              </a>
              <div className="book-form-content" key={page}>
                <Platform
                  page={page}
                  language={language}
                  onAccount={onAccount}
                />
              </div>
            </section>
          </div>
        </div>
      )}
    </div>
    {!page && <WelcomeGuide ur={ur} />}
    </>
  );
}

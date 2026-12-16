import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Eye, EyeOff } from "lucide-react";
import type { Language } from "./copy";
import type { Account } from "./api/contracts.generated";
import { Dashboard } from "./Dashboard";
import { clearLessonData } from "./catalog";

import { PracticePage } from "./Practice";

export function Platform({
  page,
  language,
  studentName,
  onAccount,
}: {
  page: "quizzes" | "viva" | "quiz" | "dashboard" | "login" | "signup";
  language: Language;
  studentName?: string;
  onAccount: (account: Account | null) => void;
}) {
  const ur = language === "ur";
  const t = (en: string, urdu: string) => (ur ? urdu : en);

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [checkPassword, setCheckPassword] = useState(false);
  const missing = [];
  if (page === "signup" && checkPassword && password) {
    if ([...password].length < 8) missing.push(t("at least 8 characters", "کم از کم ۸ حروف"));
    if (!/\p{Lu}/u.test(password)) missing.push(t("an uppercase letter", "ایک بڑا انگریزی حرف"));
    if (!/[^\p{L}\p{N}\s]/u.test(password)) missing.push(t("a symbol", "ایک علامت"));
  }
  const passwordError = missing.length > 0;
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<number>();
  const title = page === "login" ? t("Log in", "لاگ ان") : t("Sign up", "اکاؤنٹ بنائیں");
  const authRequest = useRef<AbortController | null>(null);
  const errorNotice = useRef<HTMLParagraphElement>(null);
  useEffect(() => () => authRequest.current?.abort(), []);
  useEffect(() => { if (error) errorNotice.current?.focus(); }, [error]);

  async function authenticate(event: FormEvent) {
    event.preventDefault();
    if (pending) return;
    const controller = new AbortController();
    authRequest.current = controller;
    const timeout = window.setTimeout(() => controller.abort("timeout"), 20000);
    setPending(true);
    setError(undefined);
    try {
      const response = await fetch(
        "/api/v1/auth/" + (page === "signup" ? "register" : "login"),
        {
          method: "POST",
          signal: controller.signal,
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: email.trim(),
            password,
            ...(page === "signup"
              ? { full_name: fullName.trim(), phone_number: phone.replace(/\s/g, "") }
              : {}),
          }),
        },
      );
      if (!response.ok) {
        setError(response.status);
        return;
      }
      const account = (await response.json()) as Account;
      if (
        sessionStorage.getItem("rahbar.preview.account") !== account.account_id
      )
        clearDemoProgress();
      sessionStorage.setItem("rahbar.preview.account", account.account_id);
      onAccount(account);
      setPassword("");
      location.hash = "dashboard";
    } catch {
      if (!controller.signal.aborted || controller.signal.reason === "timeout") setError(503);
    } finally {
      window.clearTimeout(timeout);
      authRequest.current = null;
      setPending(false);
    }
  }

  function clearDemoProgress() {
    sessionStorage.removeItem("rahbar.preview.account");
    sessionStorage.removeItem("rahbar.preview.lessonProgress");
    sessionStorage.removeItem("rahbar.relay.session");
    clearLessonData();
  }

  if (page === "quizzes" || page === "quiz" || page === "viva") {
    return <PracticePage ur={ur} mode={page === "quizzes" ? undefined : page} />;
  }

  if (page === "dashboard") return <Dashboard language={language} studentName={studentName}/>;
  return (
    <main className="auth-page" id="main">
      <div className="page-heading">
        <h1>{page === "signup" ? t("Create account", "اکاؤنٹ بنائیں") : title}</h1>
      </div>
      <form
        className="auth-form"
        aria-busy={pending}
        onSubmit={(event) => void authenticate(event)}
      >
        {page === "signup" && (
          <label>
            {t("Full name", "پورا نام")}
            <input
              type="text"
              required
              maxLength={120}
              name="name"
              autoComplete="name"
              placeholder={t("Ayesha Khan", "عائشہ خان")}
              dir="auto"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
            />
          </label>
        )}
        <label>
          {t("Email address", "ای میل")}
          <input
            type="email"
            dir="ltr"
            required
            name="email"
            maxLength={254}
            autoCapitalize="none"
            spellCheck={false}
            autoComplete="username"
            placeholder="ayesha@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        {page === "signup" && (
          <label>
            {t("WhatsApp number", "واٹس ایپ نمبر")}
            <input
              type="tel"
              required
              maxLength={40}
              name="phone"
              autoComplete="tel"
              inputMode="tel"
              dir="ltr"
              placeholder="+92 300 1234567"
              pattern={"\\+[1-9](?: *[0-9]){6,14}"}
              title={t("Include the country code", "ملک کا کوڈ شامل کریں")}
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
            />
          </label>
        )}
        <label htmlFor="account-password">{t("Password", "پاس ورڈ")}</label>
        <div className="password-field">
          <input
            id="account-password"
            name="password"
            type={showPassword ? "text" : "password"}
            placeholder="••••••••"
            required
            maxLength={128}
            minLength={page === "signup" ? 8 : undefined}
            pattern={
              page === "signup"
                ? "(?=.*\\p{Lu})(?=.*[^\\p{L}\\p{N}\\s]).{8,128}"
                : undefined
            }
            aria-invalid={passwordError || undefined}
            aria-describedby={passwordError ? "password-rules" : undefined}
            onBlur={() => setCheckPassword(true)}
            onInvalid={(event) => {
              const field = event.currentTarget;
              if (page !== "signup" || !field.value) return;
              event.preventDefault();
              setCheckPassword(true);
              if (field.form?.querySelector(":invalid") === field) field.focus();
            }}
            value={password}
            autoComplete={
              page === "signup" ? "new-password" : "current-password"
            }
            onChange={(event) => {
              setCheckPassword(false);
              setPassword(event.target.value);
            }}
          />
          <button
            type="button"
            aria-label={
              showPassword
                ? t("Hide password", "پاس ورڈ چھپائیں")
                : t("Show password", "پاس ورڈ دکھائیں")
            }
            aria-pressed={showPassword}
            aria-controls="account-password"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => setShowPassword((value) => !value)}
          >
            {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        </div>
        {passwordError && (
          <p className="auth-hint" id="password-rules" role="alert">
            {ur
              ? `${missing.join("، ")} شامل کریں۔`
              : `Use ${new Intl.ListFormat("en").format(missing)}.`}
          </p>
        )}
        <button className="button primary auth-submit" disabled={pending}>
          {pending ? t("Please wait…", "انتظار کریں…") : title}
        </button>
        <p className="auth-switch">
          {page === "login"
            ? t("New to Rahbar?", "رہبر پر نئے ہیں؟")
            : t("Already have an account?", "پہلے سے اکاؤنٹ ہے؟")}{" "}
          <a href={page === "login" ? "#signup" : "#login"}>
            {page === "login"
              ? t("Sign up", "اکاؤنٹ بنائیں")
              : t("Log in", "لاگ ان")}
          </a>
        </p>
      </form>
      {error && (
        <p className="notice" role="alert" tabIndex={-1} ref={errorNotice}>
          {error === 401
            ? t("Email or password is incorrect.", "ای میل یا پاس ورڈ غلط ہے۔")
            : error === 429
              ? t(
                  "Too many attempts. Try again in a minute.",
                  "بہت زیادہ کوششیں۔ ایک منٹ بعد دوبارہ کوشش کریں۔",
                )
              : error === 400
                ? t(
                    "Choose a less common password with 8 or more characters, one uppercase letter and one special character.",
                    "کم از کم ۸ حروف، ایک بڑا حرف اور ایک خاص علامت والا غیر عام پاس ورڈ منتخب کریں۔",
                  )
                : error === 409
                  ? t(
                      "Unable to register this account.",
                      "یہ اکاؤنٹ نہیں بنایا جا سکا۔",
                    )
                  : error === 422
                    ? t(
                        "Check your details and include the country code in your phone number.",
                        "اپنی معلومات چیک کریں اور فون نمبر میں ملک کا کوڈ شامل کریں۔",
                      )
                    : t(
                        "Account service is unavailable. Try again later.",
                        "اکاؤنٹ سروس دستیاب نہیں۔ بعد میں کوشش کریں۔",
                      )}
        </p>
      )}
    </main>
  );
}

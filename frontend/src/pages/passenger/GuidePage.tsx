import { useEffect } from "react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Accessibility,
  ArrowRight,
  Bell,
  BookOpen,
  Bus,
  ChevronDown,
  ChevronRight,
  Flag,
  HandCoins,
  HeartHandshake,
  Info,
  Lightbulb,
  MapPin,
  MapPinned,
  MessageCircle,
  Phone,
  QrCode,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  Ticket,
  Type,
  UserPlus,
  Users,
} from "lucide-react";
import { BackButton, CrowdingPill, LiveDot } from "../../components/ui";
import { useDocumentTitle } from "../../lib/hooks";
import type { Crowding } from "../../lib/types";
import "./GuidePage.css";

/* ------------------------------------------------------------------ */
/* Content                                                             */
/* ------------------------------------------------------------------ */
interface GuideStep {
  icon: ReactNode;
  title: string;
  body: string;
  tipLabel: string;
  tip: string;
  quote?: boolean;
}

const STEPS: GuideStep[] = [
  {
    icon: <Search size={18} />,
    title: "Find your route & stop",
    body: "Tap “Where are you going?” on Home and pick the route that starts near you and ends where you're headed. Open it to see every stop on the map and in the list — that's where you'll wait.",
    tipLabel: "What you need",
    tip: "Your stop name and your destination. For example: Polokwane CBD → Mankweng Hospital on LP1.",
  },
  {
    icon: <Ticket size={18} />,
    title: "Check the fare & times",
    body: "Every route shows the fare in credits (1 credit = R1), when the next bus is due, and how often buses run. Check the operating hours too, so you're not waiting after the last bus.",
    tipLabel: "Good to know",
    tip: "LP1 costs 15 credits (≈ R15), runs every 15 minutes, and operates 05:30–21:30.",
  },
  {
    icon: <HandCoins size={18} />,
    title: "Buy your pass",
    body: "Buy in the app with credits and your 4-digit PIN — it takes a few seconds. No phone, or prefer cash? You can pay the driver where the operator accepts cash.",
    tipLabel: "What you need",
    tip: "Enough credits for the fare and your PIN. Short on credits? Top up in your Wallet first — it's demo money, not real.",
  },
  {
    icon: <Bus size={18} />,
    title: "Wait at the right stop & check the bus",
    body: "Get to your stop a few minutes early. When a bus pulls up, check the destination sign on the front and the route code (like LP1). Not sure? Ask the driver — it's normal, and they'd rather you ask.",
    tipLabel: "Say this",
    tip: "“Does this bus go to Mankweng Hospital?”",
    quote: true,
  },
  {
    icon: <QrCode size={18} />,
    title: "Board & show your code",
    body: "Hop on and show your boarding code to the driver. Find a seat, or hold on to a handrail if the bus is busy. Paying cash? Pay the driver as you get on.",
    tipLabel: "What you need",
    tip: "Your pass open on your phone — or cash where the operator accepts it.",
  },
  {
    icon: <Flag size={18} />,
    title: "Know your stop & get off",
    body: "Follow the route timeline in the app or watch the stop names. Ask the driver to stop for you — they'll let you know when you're there. Get off when the bus stops, and mind the gap.",
    tipLabel: "Say this",
    tip: "“Please stop at Seshego Circle.”",
    quote: true,
  },
];

const RIBBON: { icon: ReactNode; label: string }[] = [
  { icon: <Search size={16} />, label: "Find your bus" },
  { icon: <Ticket size={16} />, label: "Buy a pass" },
  { icon: <MapPin size={16} />, label: "Wait & check" },
  { icon: <Flag size={16} />, label: "Ride & get off" },
];

const CROWD_ROWS: { crowd: Crowding; occ?: number; text: string }[] = [
  { crowd: "seats", text: "Plenty of room — there should be a seat for you." },
  { crowd: "standing", text: "Seats are taken, but you can stand if you're in a hurry." },
  { crowd: "standing", occ: 85, text: "Standing is allowed, but seats are nearly gone — expect it to be snug." },
  { crowd: "full", text: "This bus is full right now. You may need to wait for the next one." },
];

const FAQ: { q: string; a: ReactNode }[] = [
  {
    q: "Where is TransitHub available?",
    a: "TransitHub is live in Limpopo first — Polokwane and the routes around it. Gauteng, Western Cape, KwaZulu-Natal and the rest of South Africa are next. See “Where we're live” below for the rollout.",
  },
  {
    q: "Do I need an account?",
    a: "No. TransitHub keeps a wallet on this device, protected by a 4-digit PIN. There's no login and no personal details to hand over.",
  },
  {
    q: "What if I miss my bus?",
    a: "No stress. A pass is for the bus you chose and expires 60 minutes after you buy it in this demo. If you miss it, buy a pass for the next bus — or check the route's next ETA before you leave.",
  },
  {
    q: "Can I get a refund?",
    a: (
      <>
        Yes — if you cancel before you board. Open your pass and tap “Cancel pass &amp; refund”; the full fare goes back to your
        credits. After you've boarded, passes can't be cancelled. Your passes live in your <Link to="/wallet">Wallet</Link>.
      </>
    ),
  },
  {
    q: "Do I need data?",
    a: "You need a connection to see live bus positions and to buy a pass. TransitHub is a light web app you can add to your home screen. Low on data? Check your route and times before you leave.",
  },
  {
    q: "I don't have a phone — can I still ride?",
    a: (
      <>
        Yes. A friend can pay for you in the app (add them in the passenger stepper), or you can pay cash where the operator
        accepts it. See <a href="#paying-for-someone">“Paying for someone without a phone”</a> above.
      </>
    ),
  },
  {
    q: "Is this real money — and are the buses real?",
    a: "No. This is a pilot demo in Limpopo: credits are demo credits (1 credit = R1), no real money moves, bus positions are simulated and the operators are fictional. This guide shows how the real service would work.",
  },
];

/* ------------------------------------------------------------------ */
/* Small pieces                                                        */
/* ------------------------------------------------------------------ */
function SectionHead({
  icon,
  kicker,
  title,
  id,
  tone = "brand",
}: {
  icon: ReactNode;
  kicker?: string;
  title: string;
  id: string;
  tone?: "brand" | "amber" | "info" | "violet";
}) {
  return (
    <div className="guide-section__head">
      <span className={`guide-section__icon guide-section__icon--${tone}`} aria-hidden="true">
        {icon}
      </span>
      <div className="guide-section__heading">
        {kicker && <span className="guide-section__kicker">{kicker}</span>}
        <h2 id={id} className="guide-section__title">
          {title}
        </h2>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                               */
/* ------------------------------------------------------------------ */
export default function GuidePage() {
  useDocumentTitle("How to ride a bus");
  const { hash } = useLocation();

  // Deep links like /guide#paying-for-someone: scroll once the section exists.
  useEffect(() => {
    if (!hash) return;
    const id = decodeURIComponent(hash.replace(/^#/, ""));
    const timer = window.setTimeout(() => {
      const el = document.getElementById(id);
      if (!el) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    }, 90);
    return () => window.clearTimeout(timer);
  }, [hash]);

  return (
    <div className="page guide">
      {/* ---------- Top bar ---------- */}
      <div className="guide-top">
        <BackButton fallback="/" label="Go back" />
        <span className="guide-top__label">
          <BookOpen size={14} aria-hidden="true" /> Bus guide
        </span>
        <Link to="/routes" className="guide-top__link">
          Find a bus <ArrowRight size={13} aria-hidden="true" />
        </Link>
      </div>

      {/* ---------- Hero ---------- */}
      <header className="guide-hero">
        <svg className="guide-hero__route" viewBox="0 0 140 260" fill="none" aria-hidden="true">
          <path
            d="M118 258 C 60 244 124 186 82 148 S 26 92 62 44 S 128 20 122 4"
            stroke="rgba(248,245,236,0.42)"
            strokeWidth="4"
            strokeLinecap="round"
            strokeDasharray="1 12"
          />
          <circle cx="118" cy="258" r="7" fill="#F4B23F" stroke="#0E6B4F" strokeWidth="3" />
          <circle cx="82" cy="148" r="6" fill="#F8F5EC" stroke="#0E6B4F" strokeWidth="3" />
          <circle cx="62" cy="44" r="6" fill="#F8F5EC" stroke="#0E6B4F" strokeWidth="3" />
          <circle cx="122" cy="6" r="7" fill="#F4B23F" stroke="#0E6B4F" strokeWidth="3" />
        </svg>
        <span className="guide-hero__badge" aria-hidden="true">
          <Bus size={22} />
        </span>

        <div className="guide-hero__content">
          <span className="guide-hero__eyebrow">
            <Sparkles size={13} aria-hidden="true" /> The friendly bus guide
          </span>
          <h1 className="guide-hero__title">
            Never taken a bus?
            <br />
            <span>You've got this.</span>
          </h1>
          <p className="guide-hero__lead">
            Taxis are easy — you go to the rank and wait. Buses work a little differently: you find your route, wait at the right
            stop, and check the code before you hop on. That's it. We'll walk you through it.
          </p>
        </div>

        <ol className="guide-hero__ribbon" aria-label="Your first bus trip at a glance">
          {RIBBON.map((item, i) => (
            <li key={item.label} className="guide-hero__ribbon-item">
              <span className="guide-hero__ribbon-icon" aria-hidden="true">
                {item.icon}
                <span className="guide-hero__ribbon-num">{i + 1}</span>
              </span>
              <span className="guide-hero__ribbon-label">{item.label}</span>
            </li>
          ))}
        </ol>
      </header>

      {/* ---------- Jump links ---------- */}
      <nav className="guide-jumps no-scrollbar" aria-label="On this page">
        <a href="#steps" className="guide-jump">
          The 6 steps
        </a>
        <a href="#paying-for-someone" className="guide-jump">
          Paying for someone
        </a>
        <a href="#full-bus" className="guide-jump">
          If the bus is full
        </a>
        <a href="#plans-change" className="guide-jump">
          If plans change
        </a>
        <a href="#safety" className="guide-jump">
          Help &amp; safety
        </a>
        <a href="#where-we-live" className="guide-jump">
          Where we're live
        </a>
        <a href="#faq" className="guide-jump">
          FAQ
        </a>
      </nav>

      {/* ---------- The 6 steps ---------- */}
      <section className="guide-section" id="steps" aria-labelledby="guide-steps-title">
        <SectionHead
          id="guide-steps-title"
          kicker="Step by step"
          title="The 6 steps, start to finish"
          icon={<BookOpen size={18} />}
        />
        <p className="guide-lead">
          Read them once — they'll feel obvious by step three. You can come back here any time.
        </p>
        <ol className="guide-steps">
          {STEPS.map((step, i) => (
            <li key={step.title} className="guide-step">
              <div className="guide-step__rail" aria-hidden="true">
                <span className="guide-step__num">{i + 1}</span>
              </div>
              <div className="guide-step__card">
                <div className="guide-step__head">
                  <h3 className="guide-step__title">
                    <span className="sr-only">Step {i + 1}: </span>
                    {step.title}
                  </h3>
                  <span className="guide-step__icon" aria-hidden="true">
                    {step.icon}
                  </span>
                </div>
                <p className="guide-step__text">{step.body}</p>
                <div className={`guide-step__tip ${step.quote ? "guide-step__tip--quote" : ""}`.trim()}>
                  <span className="guide-step__tip-icon" aria-hidden="true">
                    {step.quote ? <MessageCircle size={14} /> : <Lightbulb size={14} />}
                  </span>
                  <span>
                    <strong>{step.tipLabel}:</strong> {step.quote ? <em>{step.tip}</em> : step.tip}
                  </span>
                </div>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {/* ---------- Paying for someone ---------- */}
      <section className="guide-pay" id="paying-for-someone" aria-labelledby="guide-pay-title">
        <SectionHead
          id="guide-pay-title"
          kicker="For your group"
          title="Paying for someone without a phone"
          icon={<UserPlus size={18} />}
          tone="amber"
        />
        <p className="guide-pay__lead">
          Not everyone has the app — and that's okay. You can pay for the people you're travelling with in one go, and the driver
          will know exactly who's getting on and where you're all getting off.
        </p>

        <ol className="guide-pay__flow">
          <li className="guide-pay__step">
            <span className="guide-pay__step-icon" aria-hidden="true">
              <UserPlus size={16} />
            </span>
            <div>
              <strong>Add your friends when you buy a pass</strong>
              <p>
                On the “Who's riding?” step, tap + to add the people you're paying for. You can cover up to 6 people in total,
                including you.
              </p>
            </div>
          </li>
          <li className="guide-pay__step">
            <span className="guide-pay__step-icon" aria-hidden="true">
              <Users size={16} />
            </span>
            <div>
              <strong>The driver sees your whole group</strong>
              <p>
                Their screen shows how many of you are boarding at your stop and where you're all getting off — so nobody gets
                left behind.
              </p>
            </div>
          </li>
          <li className="guide-pay__step">
            <span className="guide-pay__step-icon" aria-hidden="true">
              <QrCode size={16} />
            </span>
            <div>
              <strong>Everyone boards together</strong>
              <p>
                You show one boarding code and the driver knows your group is together. Friends without a phone can also pay cash
                where the operator accepts it — the driver counts them as walk-ups.
              </p>
            </div>
          </li>
        </ol>

        <div className="guide-pay__sees">
          <span className="guide-pay__sees-label">
            <Bus size={13} aria-hidden="true" /> What the driver sees
          </span>
          <div className="guide-pay__sees-row">
            <span>
              <Users size={14} aria-hidden="true" /> <strong>3 passengers</strong>
            </span>
            <span className="guide-pay__sees-sep" aria-hidden="true">
              ·
            </span>
            <span>
              boarding at <strong>Seshego Circle</strong>
            </span>
            <span className="guide-pay__sees-sep" aria-hidden="true">
              ·
            </span>
            <span>
              getting off at <strong>Mankweng Hospital</strong>
            </span>
          </div>
          <span className="guide-pay__sees-example">Example: you + 2 friends without the app</span>
        </div>

        <p className="guide-pay__note">
          <Info size={14} aria-hidden="true" />
          <span>
            <strong>Remember:</strong> this is a boarding pass, not a reserved seat. If the bus is full you may stand where the
            operator allows it.
          </span>
        </p>

        <div className="guide-pay__cta">
          <Link to="/routes" className="btn btn--primary">
            Buy a pass for your group <ArrowRight size={15} aria-hidden="true" />
          </Link>
          <Link to="/wallet" className="guide-pay__wallet-link">
            Top up credits <ChevronRight size={13} aria-hidden="true" />
          </Link>
        </div>
      </section>

      {/* ---------- If the bus is full ---------- */}
      <section className="guide-section" id="full-bus" aria-labelledby="guide-full-title">
        <SectionHead
          id="guide-full-title"
          kicker="No surprises"
          title="If the bus is full"
          icon={<Users size={18} />}
          tone="info"
        />
        <p className="guide-lead">
          A full bus isn't the end of the world. On routes where the operator allows it, you can stand when the seats are taken.
          The app tells you what to expect before the bus arrives.
        </p>
        <div className="guide-crowd">
          {CROWD_ROWS.map((row, i) => (
            <div key={i} className="guide-crowd__row">
              <CrowdingPill crowding={row.crowd} occupancyPercent={row.occ} />
              <span className="guide-crowd__text">{row.text}</span>
            </div>
          ))}
        </div>
        <div className="notice notice--brand guide-callout">
          <Info size={15} aria-hidden="true" />
          <span>
            <strong>How we know:</strong> crowding is reported by the driver, and the onboard count is an estimate from passes and
            walk-ups — not a sensor.
          </span>
        </div>
        <p className="guide-note">
          If the bus is full when it arrives, the driver will tell you whether you can stand or should wait for the next one. If
          you're not sure, ask — they'll help.
        </p>
      </section>

      {/* ---------- If plans change ---------- */}
      <section className="guide-section" id="plans-change" aria-labelledby="guide-plans-title">
        <SectionHead
          id="guide-plans-title"
          kicker="Flexible by design"
          title="If plans change"
          icon={<RotateCcw size={18} />}
          tone="info"
        />
        <div className="guide-plans">
          <article className="guide-plan">
            <div className="guide-plan__head">
              <span className="guide-plan__icon" aria-hidden="true">
                <RotateCcw size={16} />
              </span>
              <h3>Changed your mind before boarding?</h3>
            </div>
            <p>
              Open your pass and tap <strong>Cancel pass &amp; refund</strong> before the driver boards you — the full fare goes
              back to your credits. Once you've boarded, passes can't be cancelled.
            </p>
            <Link to="/wallet" className="section-link guide-plan__link">
              Go to my passes <ChevronRight size={14} aria-hidden="true" />
            </Link>
          </article>
          <article className="guide-plan">
            <div className="guide-plan__head">
              <span className="guide-plan__icon guide-plan__icon--amber" aria-hidden="true">
                <Bell size={16} />
              </span>
              <h3>Delays, diversions or a paused bus?</h3>
            </div>
            <p>
              Operators and drivers post delays, diversions, breakdowns and roadworks in <strong>Service alerts</strong>. Check
              them before you leave — your route page shows the latest ETA and any alerts for your route.
            </p>
            <Link to="/alerts" className="section-link guide-plan__link">
              View service alerts <ChevronRight size={14} aria-hidden="true" />
            </Link>
          </article>
        </div>
      </section>

      {/* ---------- Help & safety ---------- */}
      <section className="guide-section" id="safety" aria-labelledby="guide-safety-title">
        <SectionHead
          id="guide-safety-title"
          kicker="You're not alone"
          title="Getting help & staying safe"
          icon={<HeartHandshake size={18} />}
        />
        <div className="guide-safety">
          <div className="guide-safe">
            <span className="guide-safe__icon" aria-hidden="true">
              <Accessibility size={18} />
            </span>
            <div>
              <h3>Need a hand? Just ask.</h3>
              <p>
                Tell the driver you need help getting on or off — they'll point you to the right door and give you time. Priority
                seating is near the front. If you're unsure about anything, ask a driver or a bus marshal; you're not the only
                first-timer.
              </p>
            </div>
          </div>
          <div className="guide-safe">
            <span className="guide-safe__icon" aria-hidden="true">
              <Type size={18} />
            </span>
            <div>
              <h3>Bigger text, your way</h3>
              <p>
                Turn on <strong>Larger text</strong> in Profile and the whole app grows — including this guide. You can switch it
                back any time.
              </p>
              <Link to="/profile" className="section-link guide-safe__link">
                Open Profile <ChevronRight size={14} aria-hidden="true" />
              </Link>
            </div>
          </div>
          <div className="guide-safe">
            <span className="guide-safe__icon" aria-hidden="true">
              <ShieldCheck size={18} />
            </span>
            <div>
              <h3>Keep your things close</h3>
              <p>
                Keep your phone and bag where you can see them, especially at busy stops and on crowded buses. Have your boarding
                code ready before you board so you're not digging for it at the door.
              </p>
            </div>
          </div>
        </div>

        <div className="guide-emergency">
          <div className="guide-emergency__text">
            <span className="guide-emergency__icon" aria-hidden="true">
              <Phone size={17} />
            </span>
            <div>
              <strong>In an emergency</strong>
              <p>Call the police on 10111 or an ambulance on 10177. In a real emergency, call these numbers first.</p>
            </div>
          </div>
          <div className="guide-emergency__nums">
            <a href="tel:10111" className="guide-emergency__num">
              <span>10111</span>
              <small>Police</small>
            </a>
            <a href="tel:10177" className="guide-emergency__num">
              <span>10177</span>
              <small>Ambulance</small>
            </a>
          </div>
        </div>
      </section>

      {/* ---------- Bus words ---------- */}
      <section className="guide-section" id="words" aria-labelledby="guide-words-title">
        <SectionHead
          id="guide-words-title"
          kicker="Speak bus"
          title="Bus words, made simple"
          icon={<MessageCircle size={18} />}
          tone="violet"
        />
        <dl className="guide-words">
          <div className="guide-word">
            <dt>Route code</dt>
            <dd>The short name on the front of the bus — like LP1 or LC1.</dd>
          </div>
          <div className="guide-word">
            <dt>Stop</dt>
            <dd>Where the bus picks you up and drops you off. Routes list every stop in order.</dd>
          </div>
          <div className="guide-word">
            <dt>Boarding code</dt>
            <dd>The 4-digit number you show the driver after buying a pass.</dd>
          </div>
          <div className="guide-word">
            <dt>Frequency</dt>
            <dd>How often buses come. “Every 15 min” means a bus roughly every 15 minutes.</dd>
          </div>
        </dl>
      </section>

      {/* ---------- Where we're live ---------- */}
      <section className="guide-section" id="where-we-live" aria-labelledby="guide-where-title">
        <SectionHead
          id="guide-where-title"
          kicker="Rolling out"
          title="Where we're live"
          icon={<MapPinned size={18} />}
          tone="amber"
        />
        <div className="guide-where">
          <div className="guide-where__live">
            <span className="guide-where__live-dot">
              <LiveDot />
            </span>
            <div>
              <strong>Limpopo — live now</strong>
              <p>
                Polokwane and the routes around it: Seshego, Mankweng, Bendor, Mall of the North, Chuniespoort, Lebowakgomo and
                beyond.
              </p>
            </div>
          </div>
          <div className="guide-where__next">
            <span className="guide-where__next-label">Coming soon</span>
            <div className="guide-where__pills">
              <span>Gauteng</span>
              <span>Western Cape</span>
              <span>KwaZulu-Natal</span>
              <span>+ more provinces</span>
            </div>
          </div>
        </div>
        <p className="guide-note">
          TransitHub is live in Limpopo first — Gauteng, Western Cape and the rest of South Africa are next. We'll update this
          guide as each province goes live.
        </p>
      </section>

      {/* ---------- FAQ ---------- */}
      <section className="guide-section" id="faq" aria-labelledby="guide-faq-title">
        <SectionHead id="guide-faq-title" kicker="Good questions" title="First-timer FAQ" icon={<Sparkles size={18} />} />
        <div className="guide-faq">
          {FAQ.map((item) => (
            <details key={item.q} className="guide-faq__item">
              <summary className="guide-faq__q">
                <span>{item.q}</span>
                <span className="guide-faq__chev" aria-hidden="true">
                  <ChevronDown size={16} />
                </span>
              </summary>
              <div className="guide-faq__a">{item.a}</div>
            </details>
          ))}
        </div>
      </section>

      {/* ---------- Closing CTA ---------- */}
      <section className="guide-cta" aria-labelledby="guide-cta-title">
        <div className="guide-cta__glow" aria-hidden="true" />
        <span className="guide-cta__eyebrow">
          <Sparkles size={13} aria-hidden="true" /> Ready when you are
        </span>
        <h2 id="guide-cta-title" className="guide-cta__title">
          Your first bus is closer than you think.
        </h2>
        <p className="guide-cta__text">
          Find a route, check the fare and times, and give it a go. We'll be right here if you need a hand.
        </p>
        <div className="guide-cta__actions">
          <Link to="/routes" className="btn btn--amber btn--lg guide-cta__primary">
            Find your bus <ArrowRight size={16} aria-hidden="true" />
          </Link>
          <Link to="/wallet" className="btn btn--secondary btn--lg guide-cta__secondary">
            Open my wallet
          </Link>
        </div>
      </section>

      <p className="guide-foot">Limpopo pilot v0.2 · Simulated buses · Fictional operators · Demo credits only</p>
    </div>
  );
}

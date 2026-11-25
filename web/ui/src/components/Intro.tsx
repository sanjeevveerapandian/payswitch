// The first thing a visitor from LinkedIn sees: what this is, in one line, and the path of a payment.
// Plain facts only; nothing here claims more than the project does.
const STEPS = [
  { n: '1', title: 'PSP', text: "Ravi's payment app sends the request" },
  { n: '2', title: 'Switch', text: 'Routes it, tracks every state, recovers from failures' },
  { n: '3', title: 'Banks', text: 'Bank A debits Ravi, Bank B credits Anu' },
];

export function Intro() {
  return (
    <section className="intro" aria-labelledby="intro-title">
      <div className="intro-text">
        <p className="eyebrow">Payment switch simulator</p>
        <h1 id="intro-title">Make a payment. Break a bank. Watch the money stay put.</h1>
        <p>
          A UPI-style switch between three simulated banks, in Java 21 and Spring Boot. Every payment is
          idempotent and double-entry; when a bank fails or a reply is lost, the switch finds out what
          really happened instead of guessing. No real money moves.
        </p>
      </div>
      <ol className="intro-steps">
        {STEPS.map(s => (
          <li key={s.n}>
            <span className="intro-n" aria-hidden="true">{s.n}</span>
            <span><strong>{s.title}</strong><br /><span className="muted">{s.text}</span></span>
          </li>
        ))}
      </ol>
    </section>
  );
}

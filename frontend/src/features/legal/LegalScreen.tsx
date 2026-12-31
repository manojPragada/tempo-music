import { Link } from "react-router";
import { ChevronLeft } from "lucide-react";

const UPDATED = "December 31, 2026";
// Replace with how people can reach the owner of this instance.
const CONTACT = "admin@saidevspace.ca";

function Shell({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-bg text-text">
      <div className="mx-auto max-w-2xl px-5 py-10">
        <Link
          to="/"
          className="mb-8 inline-flex items-center gap-1 text-sm text-text-secondary hover:text-text"
        >
          <ChevronLeft size={16} /> Back to Tempo
        </Link>
        <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-1 text-sm text-text-tertiary">Last updated: {UPDATED}</p>
        <div className="legal mt-8 space-y-6 text-[15px] leading-relaxed text-text-secondary">
          {children}
        </div>
        <div className="mt-12 flex gap-4 border-t border-border pt-6 text-sm text-text-tertiary">
          <Link to="/privacy" className="hover:text-text">
            Privacy Policy
          </Link>
          <Link to="/terms" className="hover:text-text">
            Terms of Service
          </Link>
        </div>
      </div>
    </div>
  );
}

function H({ children }: { children: React.ReactNode }) {
  return <h2 className="text-lg font-semibold text-text">{children}</h2>;
}

function A({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="text-accent underline underline-offset-2"
    >
      {children}
    </a>
  );
}

function Privacy() {
  return (
    <Shell title="Privacy Policy">
      <p>
        Tempo is a private, non-commercial, personal music application. It is self-hosted and
        operated by an individual for their own use and for a small number of invited family and
        friends. It is not a commercial product, it is not advertised, and it is not open to public
        sign-up. The goal is simple: a personal place where someone&rsquo;s music lives with them,
        independent of streaming platforms.
      </p>

      <section className="space-y-2">
        <H>Information Tempo stores</H>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong>Account:</strong> a username and a securely hashed password (argon2id). No email
            address or phone number is required.
          </li>
          <li>
            <strong>Your activity in the app:</strong> your liked songs, playlists, followed artists,
            listening history, search history, and settings.
          </li>
          <li>
            <strong>Technical:</strong> a session cookie to keep you signed in, and basic server logs
            (such as IP address and timestamps) kept for security.
          </li>
        </ul>
        <p>
          All of this is stored in Tempo&rsquo;s own database on the operator&rsquo;s server. It is
          never sold, rented, or shared for advertising, and Tempo uses no third-party analytics or
          tracking.
        </p>
      </section>

      <section className="space-y-2">
        <H>How your information is used</H>
        <p>
          Solely to run the app for you: to sign you in, power your library and playlists, generate
          your personal recommendations, and remember your preferences. Each person&rsquo;s data is
          private to their own account.
        </p>
      </section>

      <section className="space-y-2">
        <H>Third-party services</H>
        <p>
          Music plays through the official <strong>YouTube IFrame Player</strong> embedded in the
          app; Tempo never downloads, copies, or stores audio or video. Search and music information
          come from the <strong>YouTube Data API v3</strong>, <strong>MusicBrainz</strong>,{" "}
          <strong>ListenBrainz</strong>, <strong>Cover Art Archive</strong>, and{" "}
          <strong>LRCLIB</strong> (lyrics). Tempo sends only your search terms and track identifiers
          to these services &mdash; never your account details.
        </p>
      </section>

      <section className="space-y-2">
        <H>YouTube API Services</H>
        <p>
          Tempo uses <strong>YouTube API Services</strong>. By using Tempo you also agree to the{" "}
          <A href="https://www.youtube.com/t/terms">YouTube Terms of Service</A>. Google&rsquo;s
          handling of any data is described in the{" "}
          <A href="https://policies.google.com/privacy">Google Privacy Policy</A>. You can review and
          revoke the access that third-party applications have to your Google account at the{" "}
          <A href="https://myaccount.google.com/permissions">Google security settings page</A>.
        </p>
        <p>
          Tempo accesses YouTube only for <em>public</em> search and for embedded playback using an
          API key. It does not connect to, read, or modify your personal YouTube or Google account.
        </p>
      </section>

      <section className="space-y-2">
        <H>Data retention</H>
        <p>
          Any text obtained from YouTube (such as titles) is refreshed or deleted within{" "}
          <strong>30 days</strong>, in line with YouTube&rsquo;s requirements. Your own data &mdash;
          likes, playlists, history &mdash; is kept until you or the operator delete it or your
          account.
        </p>
      </section>

      <section className="space-y-2">
        <H>Your choices &amp; security</H>
        <p>
          You can ask the operator to export or permanently delete your data or account at any time.
          Passwords are stored only as argon2id hashes, and the app is served over HTTPS.
        </p>
      </section>

      <section className="space-y-2">
        <H>Children</H>
        <p>Tempo is a personal service and is not directed to children under 13.</p>
      </section>

      <section className="space-y-2">
        <H>Changes &amp; contact</H>
        <p>
          This policy may be updated; the date above reflects the latest version. Questions? Contact{" "}
          <A href={`mailto:${CONTACT}`}>{CONTACT}</A>.
        </p>
      </section>
    </Shell>
  );
}

function Terms() {
  return (
    <Shell title="Terms of Service">
      <p>
        Tempo is a private, non-commercial, personal music application, self-hosted and operated by
        an individual. Access is by invitation only; accounts are created by the operator and there
        is no public sign-up. By using Tempo, you agree to these terms.
      </p>

      <section className="space-y-2">
        <H>Acceptable use</H>
        <ul className="list-disc space-y-1 pl-5">
          <li>Use Tempo for personal, non-commercial listening only.</li>
          <li>Keep your account to yourself; don&rsquo;t share your credentials.</li>
          <li>
            Don&rsquo;t attempt to disrupt, overload, reverse-engineer, or misuse the service, or use
            it to infringe anyone&rsquo;s rights.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <H>Music &amp; YouTube</H>
        <p>
          All music plays through the official YouTube player, and you agree to the{" "}
          <A href="https://www.youtube.com/t/terms">YouTube Terms of Service</A>. Tempo does not
          download, host, or redistribute any audio or video, and it claims no ownership of the music,
          artwork, or metadata, which remain the property of their respective owners.
        </p>
      </section>

      <section className="space-y-2">
        <H>No warranty</H>
        <p>
          Tempo is provided &ldquo;as is&rdquo;, without warranties of any kind. As a personal
          project, its availability is not guaranteed, and it may change or be discontinued at any
          time without notice.
        </p>
      </section>

      <section className="space-y-2">
        <H>Limitation of liability</H>
        <p>
          To the fullest extent permitted by law, the operator is not liable for any damages arising
          from the use of, or inability to use, this non-commercial personal service.
        </p>
      </section>

      <section className="space-y-2">
        <H>Termination</H>
        <p>The operator may suspend or remove any account at their discretion.</p>
      </section>

      <section className="space-y-2">
        <H>Changes &amp; contact</H>
        <p>
          These terms may be updated; the date above reflects the latest version. Questions? Contact{" "}
          <A href={`mailto:${CONTACT}`}>{CONTACT}</A>.
        </p>
      </section>
    </Shell>
  );
}

export default function LegalScreen({ kind }: { kind: "privacy" | "terms" }) {
  return kind === "privacy" ? <Privacy /> : <Terms />;
}

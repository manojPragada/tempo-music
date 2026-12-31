import { Link } from "react-router";

/**
 * Footer with required YouTube attribution ("Powered by YouTube") alongside the
 * Privacy Policy and Terms links. Shown on the homepage (logged-out and
 * logged-in) and the legal pages so YouTube branding is always visible next to
 * the Privacy link — a YouTube API Services compliance requirement.
 *
 * The inline mark approximates the YouTube logo; swap in the official branding
 * asset if a reviewer asks for the exact logo.
 */
export function SiteFooter({ className = "" }: { className?: string }) {
  return (
    <div
      className={`flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-xs text-text-tertiary ${className}`}
    >
      <a
        href="https://www.youtube.com"
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 hover:text-text"
      >
        <span>Powered by</span>
        <svg width="20" height="14" viewBox="0 0 28 20" aria-label="YouTube">
          <rect width="28" height="20" rx="5" fill="#FF0000" />
          <path d="M11 6l9 4-9 4z" fill="#fff" />
        </svg>
        <span className="font-semibold text-text/80">YouTube</span>
      </a>
      <Link to="/privacy" className="hover:text-text">
        Privacy Policy
      </Link>
      <Link to="/terms" className="hover:text-text">
        Terms of Service
      </Link>
    </div>
  );
}

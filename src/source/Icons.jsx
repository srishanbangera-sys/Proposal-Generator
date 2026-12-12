/** Crisp lightweight inline SVG icons for the Auraa studio UI. */

export function ArrowRightIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M3.5 8h9m0 0L8.75 4.25M12.5 8l-3.75 3.75"
        stroke="currentColor"
        strokeWidth="1.65"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function BriefIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <rect
        x="3.5"
        y="2.75"
        width="13"
        height="14.5"
        rx="2.2"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <path
        d="M6.75 7.25h6.5M6.75 10.5h6.5M6.75 13.75h4"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function SlidersIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M4 15.5V11m0-3V4.5M10 15.5V8m0-3V4.5M16 15.5v-3.5m0-3V4.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <circle cx="4" cy="9.5" r="2" fill="currentColor" />
      <circle cx="10" cy="6.5" r="2" fill="currentColor" />
      <circle cx="16" cy="10.5" r="2" fill="currentColor" />
    </svg>
  );
}

export function CheckSealIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="10" cy="10" r="7.25" stroke="currentColor" strokeWidth="1.6" />
      <path
        d="M6.8 10.2 9 12.4l4.4-4.6"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function DownloadIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M8 2.5v7.25m0 0 2.75-2.75M8 9.75 5.25 7M3 11.75v.75A1.5 1.5 0 0 0 4.5 14h7a1.5 1.5 0 0 0 1.5-1.5v-.75"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function EyeIcon({ off = false, className = "aa-svg-icon" }) {
  return off ? (
    <svg
      className={className}
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M3 3l14 14M8.6 8.6a2 2 0 0 0 2.8 2.8"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="M5.5 6C3.9 7.2 2.7 8.8 2.2 10c1.4 3.2 4.4 5.2 7.8 5.2 1.2 0 2.4-.3 3.4-.8M8.7 4.9c.4-.1.9-.1 1.3-.1 3.4 0 6.4 2 7.8 5.2-.5 1.1-1.2 2.1-2.1 2.9"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  ) : (
    <svg
      className={className}
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M2.2 10C3.6 6.8 6.6 4.8 10 4.8s6.4 2 7.8 5.2c-1.4 3.2-4.4 5.2-7.8 5.2S3.6 13.2 2.2 10Z"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <circle cx="10" cy="10" r="2.4" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

export function LockIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="15"
      height="15"
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
    >
      <rect
        x="3.2"
        y="7.2"
        width="9.6"
        height="6.4"
        rx="1.6"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="M5.2 7.2V5.4a2.8 2.8 0 0 1 5.6 0v1.8"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function SparkleDocIcon({ className = "aa-svg-icon" }) {
  return (
    <svg
      className={className}
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M6.5 3.5h7.2L18 7.8v11.7a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 19.5V5a1.5 1.5 0 0 1 1.5-1.5Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path
        d="M13.5 3.8v4.2h4.2M8.5 12h7M8.5 15.5h5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}


// The Zäme mark: a "Z" drawn as a chain of four linked entries (direction C, "Kette", free version
// without a tile), standing for the append-only history where every change is one commit chained to
// the last; the newest entry is red. Colours come from app.css (.logo), so the mark follows the
// theme; public/favicon.svg and docs/assets/logo.svg are the same drawing.
export default function Logo() {
  return (
    <svg class="logo" viewBox="0 0 64 64" aria-hidden="true">
      <path class="link" d="M17 17H47L17 47H47" stroke-width="5" stroke-linejoin="round" />
      <circle class="node" cx="17" cy="17" r="7.5" />
      <circle class="node" cx="47" cy="17" r="7.5" />
      <circle class="node" cx="17" cy="47" r="7.5" />
      <circle class="node last" cx="47" cy="47" r="7.5" />
    </svg>
  );
}

// The lockup: the mark beside the lettering "zäme" (square-ended strokes, the second umlaut dot
// red like the newest entry), for the sign-in and other public pages; same drawing as
// docs/assets/wordmark.svg (README, docs).
export function Wordmark() {
  return (
    <svg class="wordmark" viewBox="4 -13 157 37" role="img" aria-label="Zäme">
      <g transform="translate(0 -18.9) scale(.75)">
        <path class="link" d="M17 17H47L17 47H47" stroke-width="5" stroke-linejoin="round" />
        <circle class="node" cx="17" cy="17" r="7.5" />
        <circle class="node" cx="47" cy="17" r="7.5" />
        <circle class="node" cx="17" cy="47" r="7.5" />
        <circle class="node last" cx="47" cy="47" r="7.5" />
      </g>
      <g transform="translate(53 0)">
        <path class="link" stroke-width="4" stroke-linecap="square" stroke-linejoin="miter" stroke-miterlimit="2"
          d="M0 0H14L0 20H14M41 0V20M41 10A10 10 0 1 1 21 10A10 10 0 1 1 41 10M48 20V0M48 7A7 7 0 0 1 62 7V20M62 7A7 7 0 0 1 76 7V20M83 10H103A10 10 0 1 0 100.07 17.07" />
        <circle class="node" cx="26.5" cy="-7" r="2.7" />
        <circle class="node last" cx="35.5" cy="-7" r="2.7" />
      </g>
    </svg>
  );
}

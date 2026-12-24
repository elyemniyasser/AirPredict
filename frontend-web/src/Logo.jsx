export default function Logo({ className }) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <path className="logo-bar" d="M27 72h46v-15H33z" fill="#6ea0ff" />
      <path className="logo-right" d="M40 6h20L98 94H77z" fill="#0b5fff" />
      <path className="logo-left" d="M40 6h20L23 94H2z" fill="#0a3fae" />
    </svg>
  )
}

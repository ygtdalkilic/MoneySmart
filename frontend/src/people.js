// "Alex Demo" -> "AD", "alex@example.com" -> "AL". Shown in the round avatar.
export function initials(name) {
  if (!name) return 'MS'
  const parts = name.trim().split(/\s+/)
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase()
  }
  return parts[0].slice(0, 2).toUpperCase()
}

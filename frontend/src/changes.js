// Returns only the form fields whose value differs from the stored record, so
// edits PATCH just what the user changed.
//
// `numeric` lists fields to compare as numbers: the API may return 5000 while
// the form holds "5000.00". Empty strings count as null, matching how the
// forms send blank optional fields.
export function changedFields(original, values, { numeric = [] } = {}) {
  const changes = {}
  for (const [key, value] of Object.entries(values)) {
    const before = original[key] ?? null
    const after = value === '' ? null : value
    const differs = numeric.includes(key)
      ? Number(after) !== Number(before)
      : after !== before
    if (differs) changes[key] = value
  }
  return changes
}

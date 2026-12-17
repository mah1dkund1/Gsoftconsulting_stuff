// The API sends durations as ISO 8601 strings such as "P1DT2H30M" or "PT45.5S".
export function durationToHours(iso) {
  const m = /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?)?$/.exec(iso || '')
  if (!m) return null
  const [, d = 0, h = 0, min = 0, s = 0] = m
  return Number(d) * 24 + Number(h) + Number(min) / 60 + Number(s) / 3600
}

export function formatHours(iso) {
  const hours = durationToHours(iso)
  return hours === null ? '-' : `${hours.toFixed(1)} h`
}

export function formatDate(iso) {
  if (!iso) return '-'
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export const STATUS_LABELS = { open: 'Open', in_progress: 'In progress', resolved: 'Resolved' }

// Sound and desktop notifications. Browsers allow both only after the user clicks something,
// so "Enable alerts" calls unlockSound() and requestNotifications() from that click.

let audio: AudioContext | null = null

/** Call from a click: browsers start audio only after the user has interacted with the page. */
export function unlockSound(): void {
  try {
    audio ??= new AudioContext()
    void audio.resume()
  } catch {
    // no Web Audio in this browser: alerts stay silent
  }
}

/** A short two-note chime, generated in code (no sound file needed). */
/** A short two-note chime, generated in code (no sound file needed). Silent until unlocked. */
export function playChime(): void {
  const context = audio
  if (!context) return
  // Resuming can take a moment right after the unlocking click; play once it's running
  void context.resume().then(() => {
    const start = context.currentTime
    const notes = [880, 1320] // A5, then E6
    notes.forEach((frequency, index) => {
      const at = start + index * 0.15
      const oscillator = context.createOscillator()
      const gain = context.createGain()
      oscillator.frequency.value = frequency
      gain.gain.setValueAtTime(0.15, at)
      gain.gain.exponentialRampToValueAtTime(0.001, at + 0.3) // fade out, no click
      oscillator.connect(gain).connect(context.destination)
      oscillator.start(at)
      oscillator.stop(at + 0.3)
    })
  })
}

export type Permission = NotificationPermission | 'unsupported'

export function notificationPermission(): Permission {
  return typeof Notification === 'undefined' ? 'unsupported' : Notification.permission
}

export async function requestNotifications(): Promise<Permission> {
  if (typeof Notification === 'undefined') return 'unsupported'
  return Notification.requestPermission()
}

/** A desktop notification; clicking it brings the dashboard forward and runs `onClick`. */
export function showNotification(title: string, body: string, onClick: () => void): void {
  if (notificationPermission() !== 'granted') return
  const notification = new Notification(title, { body, tag: title })
  notification.onclick = () => {
    window.focus()
    onClick()
    notification.close()
  }
}

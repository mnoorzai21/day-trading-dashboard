// Sound and notifications. Browsers allow both only after the user clicks something,
// so "Enable alerts" calls unlockSound() and requestNotifications() from that click.
// Inside the desktop app (Tauri), notifications go through Windows / macOS instead: the
// window's browser engine blocks web notifications, and native ones show even when minimized.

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

/** True inside the desktop app's window (Tauri adds this to the pages it shows). */
export function inDesktopApp(): boolean {
  return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window
}

export function notificationPermission(): Permission {
  // Desktop apps may notify; where the system wants a yes first, the plugin asks for it
  if (inDesktopApp()) return 'granted'
  return typeof Notification === 'undefined' ? 'unsupported' : Notification.permission
}

export async function requestNotifications(): Promise<Permission> {
  if (inDesktopApp()) {
    const plugin = await import('@tauri-apps/plugin-notification')
    if (await plugin.isPermissionGranted()) return 'granted'
    return plugin.requestPermission()
  }
  if (typeof Notification === 'undefined') return 'unsupported'
  return Notification.requestPermission()
}

/** A native notification from the desktop app (loaded only there, so browsers skip the code). */
async function showDesktopNotification(title: string, body: string): Promise<void> {
  const plugin = await import('@tauri-apps/plugin-notification')
  let granted = await plugin.isPermissionGranted()
  if (!granted) granted = (await plugin.requestPermission()) === 'granted'
  if (granted) plugin.sendNotification({ title, body })
}

/** A desktop notification; in a browser, clicking it brings the dashboard forward and runs
 *  `onClick`. Native notifications can't call back into the page: a click just opens the app. */
export function showNotification(title: string, body: string, onClick: () => void): void {
  if (inDesktopApp()) {
    void showDesktopNotification(title, body).catch(() => {
      // the app is closing, or the plugin isn't available: the alert is still in the list
    })
    return
  }
  if (notificationPermission() !== 'granted') return
  const notification = new Notification(title, { body, tag: title })
  notification.onclick = () => {
    window.focus()
    onClick()
    notification.close()
  }
}

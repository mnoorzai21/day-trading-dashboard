import { afterEach, describe, expect, it } from 'vitest'
import { inDesktopApp, notificationPermission } from './notify'

const globals = window as unknown as Record<string, unknown>

describe('notifications in the desktop app', () => {
  afterEach(() => {
    delete globals.__TAURI_INTERNALS__
  })

  it('knows it runs in a browser', () => {
    expect(inDesktopApp()).toBe(false)
  })

  it('uses native notifications inside the desktop window', () => {
    globals.__TAURI_INTERNALS__ = {}

    expect(inDesktopApp()).toBe(true)
    expect(notificationPermission()).toBe('granted')
  })
})

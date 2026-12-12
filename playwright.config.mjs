import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: '**/*.spec.mjs',
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:4175',
    ...(process.env.BROWSER_CHANNEL === 'webkit'
      ? { browserName: 'webkit' }
      : { browserName: 'chromium', channel: process.env.BROWSER_CHANNEL || 'chrome' }),
    timezoneId: 'America/Los_Angeles', locale: 'en-GB'
  },
  globalSetup: './tests/preview.mjs'
})

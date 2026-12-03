import '@testing-library/jest-dom/vitest'
import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'

afterEach(() => {
  cleanup()
  globalThis.sessionStorage?.clear() // absent in `@vitest-environment node` files (devServerPort.test.js)
})

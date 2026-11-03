import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { injectGlobal } from '@emotion/css'
import { fonts } from '@workday/canvas-kit-react-fonts'

import App from './App'
import './styles.css'

import '@workday/canvas-tokens-web/css/base/_variables.css'
import '@workday/canvas-tokens-web/css/brand/_variables.css'
import '@workday/canvas-tokens-web/css/system/_variables.css'

injectGlobal({
  ...fonts,
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)

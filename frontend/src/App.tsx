import { Route, Routes } from 'react-router-dom'
import { CanvasProvider } from '@workday/canvas-kit-react/common'

import { GuidePage } from './GuidePage'
import { HomePage } from './HomePage'

export default function App() {
  return (
    <CanvasProvider>
      <div className="gq">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/guides/:id" element={<GuidePage />} />
        </Routes>
      </div>
    </CanvasProvider>
  )
}

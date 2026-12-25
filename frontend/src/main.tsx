import { lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { Gate } from './Auth'
import { Landing } from './Landing'
import { brand } from './brand'

import './style.css'
import './design.css'
import './marketing.css'

const Console = lazy(() => import('./Console'))
const loading = (
  <div className="gate" role="status">
    Opening {brand.name}…
  </div>
)
createRoot(document.getElementById('root')!).render(
  <Gate>
    {(person) =>
      location.pathname === '/' ? (
        <Landing />
      ) : (
        <Suspense fallback={loading}>
          <Console person={person} />
        </Suspense>
      )
    }
  </Gate>,
)

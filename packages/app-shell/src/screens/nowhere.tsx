import { AppLayout } from "@workspace/app-shell/screens/app-layout"
import { Nothing } from "@workspace/app-shell/screens/nothing"

/**
 * The app's not-found page: the app all the same, where a plugin that takes the address draws.
 * The server sends `/p/at/` for such an address; `next dev` comes here.
 */
export function Nowhere() {
  return (
    <AppLayout>
      <Nothing />
    </AppLayout>
  )
}

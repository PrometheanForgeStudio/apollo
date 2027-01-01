/**
 * The app's API client, typed with the assistant's own routes.
 *
 * `schema.d.ts` is generated in the template (`pnpm gen:package-api`); never edit it by hand.
 * The client itself is the app's, so sign-in and errors are handled in one place.
 */
import type { Client } from "openapi-fetch"

import { api as appApi } from "@workspace/api-client"

import type { components, paths } from "./schema.js"

export type Schemas = components["schemas"]

export const api = appApi as unknown as Client<paths>

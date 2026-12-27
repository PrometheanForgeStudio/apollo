# This app's strings

The template never changes these files after creating the app. Its own strings are in
`packages/i18n/src/locales`.

A file holds one language, keyed by namespace. A template namespace (`nav`, `settings`, ...)
gets your keys added to it, and a key the template already has is replaced. Any other name is
a new namespace:

```json
{
  "nav": { "notes": "Notes", "dashboard": "Home" },
  "notes": { "title": "Your notes" }
}
```

For another language, add `de.json` and list it in `index.ts`. Strings without a translation
show in English. Check them with `pnpm check:i18n`.

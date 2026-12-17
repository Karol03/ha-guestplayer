# Contract: Guest Player Search API

## Request

`GET /api/v1/player/search?q=<encoded query>`

Keep the existing device authentication, `search` privilege, query length limit, query decoding, rate limit, and Music Assistant connection checks. One dispatched guest search invokes the existing Music Assistant search command with `track`, `album`, `playlist`, and `artist` media types and the existing per-type limit.

## Successful Response

HTTP `200` with arrays named `tracks`, `albums`, `playlists`, and `artists`. Adding `artists` is the only success-schema change. Each array uses the existing item fields `uri`, `title`, `artist`, and `image_ref`; artist entries use the artist's returned name as `title`. Preserve original metadata, item order within each bucket, and the legacy `albums` array. The categorized UI does not consume albums. Missing upstream categories, empty queries, denied searches for authenticated devices, or an already unavailable connection yield empty arrays for the applicable categories or entire response, as before. Denied or non-dispatched searches do not issue an upstream command.

## Failure and Queue Behavior

- Preserve existing authentication, validation, and rate-limit errors, including the rate-limit retry information.
- A Music Assistant error during dispatch or a malformed reply (not an object, or a known result bucket is present but is not an array) returns HTTP `502` with a generic `search_failed` error code and no upstream error details. The client must not treat it as an empty result.
- Continue registering eligible track, album, and playlist URIs as offers for the searching device, using existing URI checks and offer limits. Do not register artist URIs. The existing queue action and its privilege checks are unchanged; searching artists does not grant authorization to queue them.
